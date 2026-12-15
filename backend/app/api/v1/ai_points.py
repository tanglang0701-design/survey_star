from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import AiPointAccount, AiPointTransaction, User
from app.schemas import ConsumePointsIn
from app.services.points import consume_points, ensure_account

router = APIRouter(prefix="/ai-points", tags=["ai-points"])


def _tx_out(tx: AiPointTransaction) -> dict:
    return {
        "id": tx.id,
        "change_amount": tx.change_amount,
        "balance_after": tx.balance_after,
        "type": tx.type,
        "remark": tx.remark,
        "ref_type": tx.ref_type,
        "ref_id": tx.ref_id,
        "created_at": tx.created_at.isoformat() if tx.created_at else None,
    }


async def _find_existing_tx(
    db: AsyncSession, user_id: int, ref_type: str | None, ref_id: str | None
) -> AiPointTransaction | None:
    if not ref_type or not ref_id:
        return None
    return await db.scalar(
        select(AiPointTransaction).where(
            AiPointTransaction.user_id == user_id,
            AiPointTransaction.ref_type == ref_type,
            AiPointTransaction.ref_id == ref_id,
        )
    )


async def _balance(db: AsyncSession, user_id: int) -> int:
    account = await db.get(AiPointAccount, user_id)
    return account.balance if account is not None else 0


@router.get("/account")
async def get_account(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    account = await ensure_account(db, user.id)
    await db.commit()
    return {
        "balance": account.balance,
        "updated_at": account.updated_at.isoformat() if account.updated_at else None,
    }


@router.get("/transactions")
async def list_transactions(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = int(
        await db.scalar(
            select(func.count())
            .select_from(AiPointTransaction)
            .where(AiPointTransaction.user_id == user.id)
        )
        or 0
    )
    rows = await db.scalars(
        select(AiPointTransaction)
        .where(AiPointTransaction.user_id == user.id)
        .order_by(AiPointTransaction.created_at.desc(), AiPointTransaction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {"items": [_tx_out(tx) for tx in rows], "total": total, "page": page, "page_size": page_size}


@router.post("/consume")
async def consume(
    payload: ConsumePointsIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """扣减 AI 点数并写入流水（供平台内 AI 助手结算调用）。

    - 余额不足返回 402；
    - 带 ref_type + ref_id 时按 (user_id, ref_type, ref_id) 幂等：已扣过直接返回既有流水。
    """
    existing = await _find_existing_tx(db, user.id, payload.ref_type, payload.ref_id)
    if existing is not None:
        return {"balance": await _balance(db, user.id), "transaction": _tx_out(existing)}

    try:
        tx = await consume_points(
            db,
            user.id,
            payload.amount,
            payload.remark,
            ref_type=payload.ref_type,
            ref_id=payload.ref_id,
        )
        await db.commit()
    except IntegrityError:
        # 并发重复请求触发唯一索引冲突：回滚后返回已存在流水
        await db.rollback()
        existing = await _find_existing_tx(db, user.id, payload.ref_type, payload.ref_id)
        if existing is not None:
            return {"balance": await _balance(db, user.id), "transaction": _tx_out(existing)}
        raise HTTPException(status_code=409, detail="扣费请求冲突，请重试")
    except ValueError as exc:
        await db.rollback()
        if "余额不足" in str(exc):
            raise HTTPException(status_code=402, detail="AI 点数余额不足")
        raise HTTPException(status_code=400, detail=str(exc))

    await db.refresh(tx)
    balance = await _balance(db, user.id)
    return {"balance": balance, "transaction": _tx_out(tx)}
