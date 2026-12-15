from mcp.server.fastmcp import Context

try:
    from mcp.server.fastmcp.exceptions import ToolError
except ImportError:  # pragma: no cover - 兼容旧版 SDK
    class ToolError(RuntimeError):
        pass


def resolve_authorization(ctx: Context) -> str:
    """从当前 MCP 请求头读取 Authorization，并原样透传给后端 REST API。

    MCP 不解析、不保存、不记录 Token；权限校验全部由后端完成。
    """
    request = getattr(getattr(ctx, "request_context", None), "request", None)
    if request is not None:
        header = request.headers.get("authorization")
        if header and header.strip():
            return header.strip()
    raise ToolError("未携带 API Token，请在 MCP 客户端配置请求头 Authorization: Bearer svt_xxx")
