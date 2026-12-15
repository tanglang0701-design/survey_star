"""仅清理自动化测试创建的临时账号及其数据（用户名以测试前缀开头）。

不会删除演示账号 demo，也不会删除用户手动注册的账号与问卷数据。

用法：cd backend && uv run python scripts/cleanup_test_data.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, or_, select  # noqa: E402

from app.db.session import async_session_factory  # noqa: E402
from app.models import (  # noqa: E402
    AiPointAccount,
    AiPointTransaction,
    Response,
    ResponseAnswer,
    Survey,
    SurveyPage,
    SurveyQuestion,
    User,
)

TEST_PREFIXES = ("tester_", "other_", "ui_", "extra_", "edge_", "help_", "shuffle_")


async def main() -> None:
    async with async_session_factory() as db:
        user_filter = or_(*[User.username.like(f"{p}%") for p in TEST_PREFIXES])
        users = list(await db.scalars(select(User).where(user_filter)))
        user_ids = [u.id for u in users]
        if not user_ids:
            print("没有需要清理的测试账号")
            return
        surveys = list(await db.scalars(select(Survey).where(Survey.user_id.in_(user_ids))))
        survey_ids = [s.id for s in surveys]
        if survey_ids:
            response_ids = list(
                await db.scalars(select(Response.id).where(Response.survey_id.in_(survey_ids)))
            )
            if response_ids:
                await db.execute(delete(ResponseAnswer).where(ResponseAnswer.response_id.in_(response_ids)))
                await db.execute(delete(Response).where(Response.id.in_(response_ids)))
            await db.execute(delete(SurveyPage).where(SurveyPage.survey_id.in_(survey_ids)))
            await db.execute(delete(SurveyQuestion).where(SurveyQuestion.survey_id.in_(survey_ids)))
            await db.execute(delete(Survey).where(Survey.id.in_(survey_ids)))
        await db.execute(delete(AiPointTransaction).where(AiPointTransaction.user_id.in_(user_ids)))
        await db.execute(delete(AiPointAccount).where(AiPointAccount.user_id.in_(user_ids)))
        await db.execute(delete(User).where(User.id.in_(user_ids)))
        await db.commit()
        print(f"已清理测试账号 {len(user_ids)} 个、问卷 {len(survey_ids)} 份（保留 demo 与手动注册账号）")


if __name__ == "__main__":
    asyncio.run(main())
