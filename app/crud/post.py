#libs
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, update

#app
from app.models.post import Post
from app.schemas.post import PostCreate, PostReplace, PostUpdate

async def get_post(db: AsyncSession, post_id: int) -> Post | None:
    result = await db.execute(select(Post).where(Post.id == post_id))
    return result.scalar_one_or_none()

async def get_posts(db: AsyncSession, limit: int = 20, skip: int = 0) -> list[Post]:
    # получаем все посты с пагинацией и ранжированием
    result = await db.execute(
            select(Post).order_by(desc(Post.created_at)).offset(skip).limit(limit)
        )
    return list(result.scalars().all())

async def create_post(db: AsyncSession, data: PostCreate) -> Post:
    post = Post(title = data.title, content = data.content)
    
    db.add(post)
    await db.commit()
    await db.refresh(post)
    
    return post

async def update_post(db: AsyncSession, post: Post, data: PostUpdate) -> Post:
    update_data = data.model_dump(exclude_unset=True)

    if not update_data:
        return post

    for field, value in update_data.items():
        setattr(post, field, value)

    await db.commit()
    await db.refresh(post)

    return post

async def delete_post(db: AsyncSession, post: Post) -> None:
    await db.delete(post)
    await db.commit()

async def replace_post(db: AsyncSession, post: Post, data: PostReplace) -> Post:
    post.title = data.title
    post.content = data.content
    await db.commit()
    await db.refresh(post)
    return post

async def increment_views(db: AsyncSession, post_id: int) -> None:
    # Атомарный инкремент — без race condition при параллельных запросах
    await db.execute(
        update(Post).where(Post.id == post_id).values(views=Post.views + 1)
    )
    await db.commit()