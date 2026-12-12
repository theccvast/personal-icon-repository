"""Provider 抽象与注册表（K-001、K-002、K-006）。

Provider 负责配置字段、校验、读取、Retrieval、外部响应解析与转换为 Raw Result；
不同 Provider 只消费自己现实能利用且有意义的 Search Context 字段，不建全局
send-all 投影层。固定 API Catalog 的身份由各 Provider 显式声明，不包含运行筛选项。
"""

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from .search.context import CanonicalSearchContext


@dataclass(frozen=True)
class RawResult:
    """Provider 产物：尚未过滤/排序为 Candidate 的原始结果（K-002、PRD 3300）。"""

    provider_type: str
    source_id: str
    display_name: str
    fetch_locator: dict
    metadata: dict = field(default_factory=dict)
    origin: str = "remote"


@runtime_checkable
class Provider(Protocol):
    """Provider 最小接口（K-001）。

    `search` 必须；`browse` / `materialize_locator` 可选，不要求所有 Provider 实现。
    """

    provider_type: str

    # 身份字段白名单（L-003）：Source Store 更新 config 时拒绝修改这些 key；
    # 未声明的 Provider 视为无身份字段（调用方以 getattr 默认空集合处理）。
    immutable_config_keys: frozenset[str]

    def validate_config(self, config: dict) -> dict:
        """校验并规范化自身 config；非法抛 ValueError / ApiError。"""
        ...

    def identity_locator(self, config: dict) -> dict:
        """从已校验 config 返回规范化、可 JSON 序列化的来源身份定位对象。"""
        ...

    def search(self, context: CanonicalSearchContext, source: dict) -> list[RawResult]:
        ...

    def browse(self, source: dict, cursor: str | None = None) -> list[RawResult]:
        ...

    def materialize_locator(self, raw_result: RawResult):
        ...


_registry: dict[str, Provider] = {}


def register_provider(provider: Provider) -> None:
    _registry[provider.provider_type] = provider


def get_provider(provider_type: str) -> Provider | None:
    return _registry.get(provider_type)


def provider_types() -> set[str]:
    return set(_registry)


# 当前内置 Provider 的 Source Type 约束。自定义 Provider 可在实例上声明 source_type。
# 第一版固定 API Catalog；不提供任意 URL API Provider。
BUILTIN_API_PROVIDER_TYPES = frozenset({"iconify", "grida", "open_icon"})

_PROVIDER_SOURCE_TYPES = {
    "github": "git",
    **{provider_type: "api" for provider_type in sorted(BUILTIN_API_PROVIDER_TYPES)},
    "url_icon_resolver": "resolver",
}


def expected_source_type(provider: Provider) -> str | None:
    """返回 Provider 允许创建的 Source Type；未声明的扩展 Provider 不强行推断。"""
    declared = getattr(provider, "source_type", None)
    if declared is not None:
        return declared
    return _PROVIDER_SOURCE_TYPES.get(provider.provider_type)


def get_identity_locator(provider: Provider, normalized_config: dict) -> dict:
    """调用 Provider 身份契约；固定 API Catalog 必须显式返回稳定 Catalog 定位。

    已声明身份字段的 Provider 只取这些字段；尚未实现身份方法的旧 Provider
    暂以完整规范化 config 防止不同配置意外折叠。固定 API Provider 的运行筛选项
    不得进入 identity_locator；不得从用户配置中读取任意 API URL。
    """
    identity_method = getattr(provider, "identity_locator", None)
    if callable(identity_method):
        locator = identity_method(normalized_config)
    else:
        immutable_keys = getattr(provider, "immutable_config_keys", frozenset())
        if immutable_keys:
            locator = {
                key: normalized_config[key]
                for key in sorted(immutable_keys)
                if key in normalized_config
            }
        else:
            locator = dict(normalized_config)

    if not isinstance(locator, dict):
        raise ValueError("identity_locator 必须返回 JSON 对象")
    return locator
