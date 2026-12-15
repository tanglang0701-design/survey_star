from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AiPointAccount, AiPointTransaction


async def ensure_account(db: AsyncSession, user_id: int) -> AiPointAccount:
    account = await db.get(AiPointAccount, user_id)
    if account is None:
        account = AiPointAccount(user_id=user_id, balance=0)
        db.add(account)
        await db.flush()
    return account


async def change_points(
    db: AsyncSession,
    user_id: int,
    amount: int,
    type_: str,
    remark: str = "",
    ref_type: str | None = None,
    ref_id: str | None = None,
) -> AiPointTransaction:
    """增减 AI 点数并写入流水（同一事务内完成），供后续 AI 功能调用。

    amount > 0 为增加，amount < 0 为消费；余额不足时抛出 ValueError。
    """
    if amount == 0:
        raise ValueError("变动点数不能为 0")
    account = await db.scalar(
        select(AiPointAccount).where(AiPointAccount.user_id == user_id).with_for_update()
    )
    if account is None:
        account = AiPointAccount(user_id=user_id, balance=0)
        db.add(account)
        await db.flush()
    new_balance = account.balance + amount
    if new_balance < 0:
        raise ValueError("AI 点数余额不足")
    account.balance = new_balance
    tx = AiPointTransaction(
        user_id=user_id,
        change_amount=amount,
        balance_after=new_balance,
        type=type_,
        remark=remark,
        ref_type=ref_type,
        ref_id=ref_id,
    )
    db.add(tx)
    await db.flush()
    return tx


async def add_points(db: AsyncSession, user_id: int, amount: int, remark: str = "", **kwargs) -> AiPointTransaction:
    return await change_points(db, user_id, abs(amount), "grant", remark, **kwargs)


async def consume_points(db: AsyncSession, user_id: int, amount: int, remark: str = "", **kwargs) -> AiPointTransaction:
    return await change_points(db, user_id, -abs(amount), "consume", remark, **kwargs)
