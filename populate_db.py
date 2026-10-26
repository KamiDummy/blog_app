import asyncio
import selectors
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import delete, select, update

import models
from config import settings
from database import AsyncSessionLocal, engine
from image_utils import _get_s3_client
from main import app

USERS = [
    {
        "username": "ArturKamus",
        "email": "artur@example.com",
        "password": "TestPassword1!",
    },
    {
        "username": "DemoAuthor",
        "email": "author@example.com",
        "password": "TestPassword2!",
    },
    {
        "username": "DemoReader",
        "email": "reader@example.com",
        "password": "TestPassword3!",
    },
]

POSTS = [
    {
        "title": "Async database access",
        "content": "Async sessions let the API serve other requests while a query runs.",
    },
    {
        "title": "Validating input with Pydantic",
        "content": "Schemas reject invalid requests before they reach endpoint logic.",
    },
    {
        "title": "Hashing passwords",
        "content": "Passwords are stored as Argon2 hashes and never in plain text.",
    },
    {
        "title": "Token authentication",
        "content": "Signed access tokens identify the user and expire after a set time.",
    },
    {
        "title": "Checking ownership",
        "content": "Only the author of a post can edit or delete it.",
    },
    {
        "title": "Paginating results",
        "content": "Skip and limit parameters keep responses small as data grows.",
    },
    {
        "title": "Schema migrations",
        "content": "Versioned migrations make database changes repeatable.",
    },
    {
        "title": "Storing images in S3",
        "content": "Object storage keeps uploads separate from the app server.",
    },
    {
        "title": "Resetting passwords",
        "content": "Reset tokens are hashed in the database and expire.",
    },
    {
        "title": "Testing an async API",
        "content": "Fixtures provide an isolated database and a mocked storage bucket.",
    },
    {
        "title": "Health checks",
        "content": "A health endpoint reports whether the database is reachable.",
    },
    {
        "title": "Dependency injection",
        "content": "Shared dependencies keep endpoints short and easy to test.",
    },
]

OLDEST_POST = {
    "title": "Welcome to the blog",
    "content": "This is the oldest demo post. It appears at the end of the list.",
}


async def clear_existing_data() -> None:
    # Delete profile pictures from S3 (need DB records to know which files)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(models.User.image_file).where(models.User.image_file.is_not(None)),
        )
        filenames = result.scalars().all()

    if filenames:
        s3 = _get_s3_client()
        s3.delete_objects(
            Bucket=settings.s3_bucket_name,
            Delete={"Objects": [{"Key": f"profile_pics/{f}"} for f in filenames]},
        )
        print(f"Deleted {len(filenames)} images from S3")

    # Clear database tables (order respects foreign keys)
    async with AsyncSessionLocal() as db:
        await db.execute(delete(models.PasswordResetToken))
        await db.execute(delete(models.Post))
        await db.execute(delete(models.User))
        await db.commit()
    print("Cleared existing data")


async def update_post_dates() -> None:
    now = datetime.now(UTC)

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(models.Post).order_by(models.Post.id))
        posts = result.scalars().all()

        if not posts:
            return

        # First post (OLDEST_POST) is the oldest - ~90 days ago
        await db.execute(
            update(models.Post)
            .where(models.Post.id == posts[0].id)
            .values(date_posted=now - timedelta(days=90)),
        )

        # Remaining posts: each ~1.5 days newer than previous
        for i, post in enumerate(posts[1:], start=1):
            days_ago = (len(posts) - i) * 1.5
            hours_offset = (i * 7) % 24
            post_date = now - timedelta(days=days_ago, hours=hours_offset)
            await db.execute(
                update(models.Post)
                .where(models.Post.id == post.id)
                .values(date_posted=post_date),
            )

        await db.commit()
    print("Updated post dates")


async def populate() -> None:
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://localhost",
    ) as client:
        # Clear existing data (S3 images first, then database)
        await clear_existing_data()

        users: list[dict] = []

        print(f"\nCreating {len(USERS)} users...")
        for user_data in USERS:
            response = await client.post(
                "/api/users",
                json={
                    "username": user_data["username"],
                    "email": user_data["email"],
                    "password": user_data["password"],
                },
            )
            response.raise_for_status()
            user = response.json()
            print(f"  Created: {user['username']}")

            response = await client.post(
                "/api/users/token",
                data={
                    "username": user_data["email"],
                    "password": user_data["password"],
                },
            )
            response.raise_for_status()
            token = response.json()["access_token"]

            users.append(
                {"id": user["id"], "username": user["username"], "token": token},
            )

        print(f"\nCreating {len(POSTS) + 1} posts...")

        # First create OLDEST_POST (will become oldest after date update)
        response = await client.post(
            "/api/posts",
            json={"title": OLDEST_POST["title"], "content": OLDEST_POST["content"]},
            headers={"Authorization": f"Bearer {users[0]['token']}"},
        )
        response.raise_for_status()
        print(f"  Created: '{OLDEST_POST['title']}'")

        # Create remaining posts in reverse (last in list = oldest, first = newest)
        for i, post_data in enumerate(reversed(POSTS)):
            user = users[i % len(users)]
            response = await client.post(
                "/api/posts",
                json={
                    "title": post_data["title"],
                    "content": post_data["content"],
                },
                headers={"Authorization": f"Bearer {user['token']}"},
            )
            response.raise_for_status()
            title = post_data["title"]
            print(
                (
                    f"  Created: '{title[:50]}...'"
                    if len(title) > 50
                    else f"  Created: '{title}'"
                ),
            )

        print("\nUpdating post dates...")
        await update_post_dates()

    await engine.dispose()

    print("\nDone!")
    print(f"  {len(USERS)} users")
    print(f"  {len(POSTS) + 1} posts")


if __name__ == "__main__":
    asyncio.run(
        populate(),
        loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
    )
