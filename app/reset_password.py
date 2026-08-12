"""容器内密码重置（决策记录第 8 节）。

忘记密码时在容器内执行 reset-password：将登录密码重置为默认值 password，
正式改密仍在 UI 设置页。
"""

from icon_library import auth
from icon_library.config import build_paths
from icon_library.transactions import transaction

DEFAULT_PASSWORD = "password"


def reset_password(paths) -> None:
    """将登录密码重置为默认值（复用同一哈希入口，与 UI 设置一致）。"""
    with transaction(paths) as conn:
        cursor = conn.execute(
            "UPDATE settings SET auth_password_hash = ? WHERE id = 1",
            (auth.hash_password(DEFAULT_PASSWORD),),
        )
        if cursor.rowcount != 1:
            raise RuntimeError("settings 行缺失，无法重置密码")


def main() -> None:
    try:
        reset_password(build_paths())
    except Exception as error:
        raise SystemExit(f"密码重置失败：{error}")
    print("密码已重置为默认值 password，请尽快登录并在设置页修改密码。")


if __name__ == "__main__":
    main()
