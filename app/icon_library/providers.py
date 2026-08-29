"""Provider 抽象与注册表（K-001、K-002、K-006）。

Provider 负责配置字段、校验、读取、Retrieval、外部响应解析与转换为 Raw Result；
不同 Provider 只消费自己现实能利用且有意义的 Search Context 字段，不建全局
send-all 投影层。内置 Provider（GitHub / API / Resolver）由后续阶段注册。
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
