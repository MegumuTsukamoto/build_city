# -*- coding: utf-8 -*-
from dataclasses import dataclass, field
from typing import Dict, List, Set

# ---- カード定義用データクラス ----
@dataclass(frozen=True)
class Card:
    name: str
    cost: int
    color: str  # "blue" | "green" | "red" | "purple"
    triggers: Set[int]  # 起動するサイコロ合計（1〜12）
    base_income: int | None = None  # 固定収入（依存型は None）
    effect: str | None = None       # "cheese_factory" などの識別子
    icon: str | None = None         # 任意：アイコン種別（集計用）

@dataclass
class Player:
    name: str
    coins: int = 3
    establishments: Dict[str, int] = field(default_factory=dict)  # カード名 -> 枚数
    landmarks: Dict[str, bool] = field(default_factory=lambda: {
        "駅": False, "ショッピングモール": False, "遊園地": False, "電波塔": False
    })

    # 所持数取得
    def count(self, card_name: str) -> int:
        return self.establishments.get(card_name, 0)

    # 購入（サプライは app/logic 側で減らす）
    def add_card(self, card_name: str, n: int = 1) -> None:
        self.establishments[card_name] = self.count(card_name) + n

    # 交換時の除去（存在チェックは呼び出し側で）
    def remove_card(self, card_name: str, n: int = 1) -> None:
        cur = self.count(card_name)
        if n >= cur:
            self.establishments.pop(card_name, None)
        else:
            self.establishments[card_name] = cur - n

    # ランドマーク補助
    def has_station(self) -> bool:
        return self.landmarks.get("駅", False)

    def has_mall(self) -> bool:
        return self.landmarks.get("ショッピングモール", False)

    def has_amusement(self) -> bool:
        return self.landmarks.get("遊園地", False)

    def has_radio(self) -> bool:
        return self.landmarks.get("電波塔", False)

    def all_landmarks_built(self) -> bool:
        return all(self.landmarks.values())

# ---- 基本セットのカード（サプライ） ----
# ルール表に合わせた日本語名称
CARDS: Dict[str, Card] = {
    # 青（誰のターンでも起動）
    "麦畑": Card("麦畑", 1, "blue", {1}, base_income=1, icon="grain"),
    "牛小屋": Card("牛小屋", 1, "blue", {2}, base_income=1, icon="cow"),
    "森": Card("森", 3, "blue", {5}, base_income=1, icon="gear"),
    "鉱山": Card("鉱山", 6, "blue", {9}, base_income=5, icon="factory"),
    "リンゴ園": Card("リンゴ園", 3, "blue", {10}, base_income=3, icon="fruit"),

    # 緑（自分のターンのみ）
    "パン屋": Card("パン屋", 1, "green", {2, 3}, base_income=1, icon="shop"),
    "コンビニエンスストア": Card("コンビニエンスストア", 4, "green", {4}, base_income=3, icon="shop"),
    "チーズ工場": Card("チーズ工場", 5, "green", {7}, effect="cheese_factory", icon="factory"),
    "家具工場": Card("家具工場", 6, "green", {8}, effect="furniture_factory", icon="factory"),
    "野菜と果物の市場": Card("野菜と果物の市場", 2, "green", {11, 12}, effect="market", icon="market"),

    # 赤（他人のターンで起動：振った人から徴収）
    "カフェ": Card("カフェ", 2, "red", {3}, base_income=1, icon="cafe"),
    "ハンバーガーショップ": Card("ハンバーガーショップ", 3, "red", {8}, base_income=2, icon="cafe"),
    "ピザ屋": Card("ピザ屋", 4, "red", {9, 10}, base_income=3, icon="cafe"),

    # 紫（自分のターンのみ・1人1件制限）
    # ※本要件の表に合わせて「放送局=銀行から6」を採用（版によって挙動差あり）
    "放送局": Card("放送局", 6, "purple", {6}, effect="tv_station"),
    "スタジアム": Card("スタジアム", 6, "purple", {6}, effect="stadium"),
    "ビジネスセンター": Card("ビジネスセンター", 8, "purple", {6}, effect="business_center"),
}

# サプライ初期枚数（表に合わせ各4枚）
SUPPLY_INITIAL_COUNTS: Dict[str, int] = {name: 4 for name in CARDS.keys()}

# ---- ランドマーク ----
LANDMARK_COSTS: Dict[str, int] = {
    "駅": 4,
    "ショッピングモール": 10,
    "遊園地": 16,
    "電波塔": 22,
}
