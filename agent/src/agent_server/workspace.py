from __future__ import annotations

import logging
import shutil
from pathlib import Path

from agent_server.config import settings

logger = logging.getLogger("agent.workspace")


def thread_workspace(user_id: int, thread_id) -> Path:
    return settings.workspace_path / str(user_id) / str(thread_id)


def prepare_thread_workspace(user_id: int, thread_id) -> Path:
    """为会话准备工作区：创建目录并把技能文件复制到 /skills/ 下（供 SkillsMiddleware 加载）。"""
    root = thread_workspace(user_id, thread_id)
    root.mkdir(parents=True, exist_ok=True)
    src_skills = settings.skills_path
    dst_skills = root / "skills"
    if src_skills.exists():
        try:
            shutil.copytree(src_skills, dst_skills, dirs_exist_ok=True)
        except Exception as exc:  # noqa: BLE001
            logger.warning("copy skills failed: %s", exc)
    else:
        logger.warning("skills dir not found: %s", src_skills)
    (root / "memories").mkdir(exist_ok=True)
    return root


def remove_thread_workspace(user_id: int, thread_id) -> None:
    root = thread_workspace(user_id, thread_id)
    try:
        if root.exists():
            shutil.rmtree(root, ignore_errors=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("remove workspace failed: %s", exc)
