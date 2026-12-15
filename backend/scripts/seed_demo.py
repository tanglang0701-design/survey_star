"""创建/重置演示账号（demo / demo123456），方便直接登录测试，无需每次重新注册。

用法：cd backend && uv run python scripts/seed_demo.py
幂等：账号已存在时会重置密码与昵称，并确保 AI 点数账户存在。
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.session import async_session_factory  # noqa: E402
from app.models import User  # noqa: E402
from app.services.points import ensure_account  # noqa: E402

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo123456"
DEMO_NICKNAME = "演示账号"


async def main() -> None:
    async with async_session_factory() as db:
        user = await db.scalar(select(User).where(User.username == DEMO_USERNAME))
        if user is None:
            user = User(
                username=DEMO_USERNAME,
                password_hash=hash_password(DEMO_PASSWORD),
                nickname=DEMO_NICKNAME,
                status="active",
            )
            db.add(user)
            await db.flush()
            action = "已创建"
        else:
            user.password_hash = hash_password(DEMO_PASSWORD)
            user.nickname = DEMO_NICKNAME
            user.status = "active"
            action = "已重置"
        await ensure_account(db, user.id)
        await db.commit()
        print(f"演示账号{action}：用户名 {DEMO_USERNAME} / 密码 {DEMO_PASSWORD}（id={user.id}）")


if __name__ == "__main__":
    asyncio.run(main())
