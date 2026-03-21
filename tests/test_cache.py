#libs
import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_get_post_cache_miss(client: AsyncClient):
    # Создаём пост
    create_resp = await client.post("/posts/", json={"title": "Test", "content": "Hello"})
    assert create_resp.status_code == 201
    post_id = create_resp.json()["id"]

    # Первый GET — должен пойти в БД
    resp = await client.get(f"/posts/{post_id}")
    assert resp.status_code == 200
    assert resp.headers["X-Cache"] == "MISS"
    assert resp.json()["title"] == "Test"

@pytest.mark.asyncio
async def test_get_post_cache_hit(client: AsyncClient):
    # Создаём пост
    create_resp = await client.post("/posts/", json={"title": "Test", "content": "Hello"})
    post_id = create_resp.json()["id"]

    # Первый GET — кладёт в кэш
    await client.get(f"/posts/{post_id}")

    # Второй GET — должен прийти из Redis
    resp = await client.get(f"/posts/{post_id}")
    assert resp.status_code == 200
    assert resp.headers["X-Cache"] == "HIT"

@pytest.mark.asyncio
async def test_cache_invalidated_on_update(client: AsyncClient):
    # Создаём пост и прогреваем кэш
    create_resp = await client.post("/posts/", json={"title": "Old title", "content": "Hello"})
    post_id = create_resp.json()["id"]
    await client.get(f"/posts/{post_id}")

    # Обновляем — кэш должен инвалидироваться
    await client.patch(f"/posts/{post_id}", json={"title": "New title"})

    # Следующий GET должен вернуть новые данные из БД
    resp = await client.get(f"/posts/{post_id}")
    assert resp.status_code == 200
    assert resp.headers["X-Cache"] == "MISS"
    assert resp.json()["title"] == "New title"

@pytest.mark.asyncio
async def test_cache_invalidated_on_delete(client: AsyncClient):
    # Создаём пост и прогреваем кэш
    create_resp = await client.post("/posts/", json={"title": "Test", "content": "Hello"})
    post_id = create_resp.json()["id"]
    await client.get(f"/posts/{post_id}")

    # Удаляем — кэш должен инвалидироваться
    delete_resp = await client.delete(f"/posts/{post_id}")
    assert delete_resp.status_code == 204

    # Следующий GET должен вернуть 404
    resp = await client.get(f"/posts/{post_id}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_nonexistent_post_returns_404(client: AsyncClient):
    resp = await client.get("/posts/999999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_nonexistent_post_returns_404(client: AsyncClient):
    resp = await client.patch("/posts/999999", json={"title": "X"})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_nonexistent_post_returns_404(client: AsyncClient):
    resp = await client.delete("/posts/999999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_create_post_validation(client: AsyncClient):
    # Пустой title должен вернуть 422
    resp = await client.post("/posts/", json={"title": "", "content": "Hello"})
    assert resp.status_code == 422

    # Пустой content должен вернуть 422
    resp = await client.post("/posts/", json={"title": "Test", "content": ""})
    assert resp.status_code == 422