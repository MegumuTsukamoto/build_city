# -*- coding: utf-8 -*-
from __future__ import annotations
import random
from typing import Dict, List, Tuple, Optional
from dataclasses import asdict

from game_rules import Player, CARDS, SUPPLY_INITIAL_COUNTS, LANDMARK_COSTS, Card

# ---- ダイス ----
def roll_dice(num_dice: int = 1) -> Tuple[List[int], int]:
    dice = [random.randint(1, 6) for _ in range(num_dice)]
    return dice, sum(dice)

# ---- 支払い（不足時はあるだけ払う） ----
def process_payment(payer: Player, recipient: Player, amount: int, log: List[str]) -> int:
    pay = min(payer.coins, amount)
    payer.coins -= pay
    recipient.coins += pay
    log.append(f"{payer.name} → {recipient.name} に {pay} 支払い（要求 {amount}）")
    return pay

# ---- 赤（順序：振った人の左隣から反時計回り） ----
def process_red_income(dice_sum: int, roller_idx: int, players: List[Player], log: List[str]) -> None:
    N = len(players)
    roller = players[roller_idx]
    order = [(roller_idx + i) % N for i in range(1, N)]  # 左隣→…
    for idx in order:
        p = players[idx]
        # 該当する赤カードの合計請求額
        claim = 0
        for name in ("カフェ", "ハンバーガーショップ", "ピザ屋"):
            card = CARDS[name]
            if dice_sum in card.triggers:
                n = p.count(name)
                if n == 0:
                    continue
                inc = card.base_income or 0
                # ショッピングモール補正：カフェのみ +1
                if name == "カフェ" and p.has_mall():
                    inc += 1
                claim += inc * n
        if claim > 0:
            process_payment(roller, p, claim, log)

# ---- 青＋緑（同時解決） ----
def process_blue_green_income(dice_sum: int, roller_idx: int, players: List[Player], log: List[str]) -> None:
    # 先に計算→あとで反映（同時解決の近似）
    deltas = [0 for _ in players]
    roller = players[roller_idx]
    for i, p in enumerate(players):
        # 青：誰のターンでも
        income_blue = 0
        for name in ("麦畑", "牛小屋", "森", "鉱山", "リンゴ園"):
            card = CARDS[name]
            if dice_sum in card.triggers:
                income_blue += (card.base_income or 0) * p.count(name)

        # 緑：自分のターンのみ
        income_green = 0
        if i == roller_idx:
            # 固定額
            for name in ("パン屋", "コンビニエンスストア"):
                card = CARDS[name]
                if dice_sum in card.triggers:
                    inc = (card.base_income or 0)
                    # ショッピングモール補正：パン屋のみ +1
                    if name == "パン屋" and p.has_mall():
                        inc += 1
                    income_green += inc * p.count(name)
            # 依存型（工場/市場）
            # チーズ工場：牛小屋×3
            if dice_sum in CARDS["チーズ工場"].triggers:
                income_green += 3 * p.count("チーズ工場") * p.count("牛小屋")
            # 家具工場：森×3
            if dice_sum in CARDS["家具工場"].triggers:
                income_green += 3 * p.count("家具工場") * p.count("森")
            # 野菜と果物の市場：麦畑+リンゴ園 ×2
            if dice_sum in CARDS["野菜と果物の市場"].triggers:
                n_source = p.count("麦畑") + p.count("リンゴ園")
                income_green += 2 * p.count("野菜と果物の市場") * n_source

        delta = income_blue + income_green
        deltas[i] = delta

    # 反映
    for i, d in enumerate(deltas):
        if d > 0:
            players[i].coins += d
            who = "(手番)" if i == roller_idx else ""
            log.append(f"{players[i].name} が銀行から {d} 獲得 {who}")

# ---- 紫（自分のターンのみ） ----
def process_purple(dice_sum: int, roller_idx: int, players: List[Player], log: List[str]) -> dict:
    roller = players[roller_idx]
    pending: dict = {}
    # 放送局：6 で銀行から +6
    if roller.count("放送局") > 0 and dice_sum in CARDS["放送局"].triggers:
        roller.coins += 6 * roller.count("放送局")
        log.append(f"{roller.name} 放送局で 銀行から +{6 * roller.count('放送局')}")

    # スタジアム：6 で各プレイヤーから +2
    if roller.count("スタジアム") > 0 and dice_sum in CARDS["スタジアム"].triggers:
        take = 2 * roller.count("スタジアム")
        for i, p in enumerate(players):
            if i == roller_idx:
                continue
            paid = min(p.coins, take)
            p.coins -= paid
            roller.coins += paid
            log.append(f"{roller.name} スタジアム：{p.name} から {paid} 受取（要求 {take}）")

    # ビジネスセンター：6 で施設交換（要 UI 選択）
    if roller.count("ビジネスセンター") > 0 and dice_sum in CARDS["ビジネスセンター"].triggers:
        # 交換対象が存在するかの判定だけ行い、UI はアプリ側で
        eligible_opponents = []
        for i, p in enumerate(players):
            if i == roller_idx:
                continue
            if any(name for name, c in p.establishments.items() if c > 0 and CARDS[name].color != "purple"):
                eligible_opponents.append(i)
        if any(name for name, c in roller.establishments.items() if c > 0 and CARDS[name].color != "purple") and eligible_opponents:
            pending = {
                "business_center": {
                    "roller_idx": roller_idx,
                    "opponents": eligible_opponents
                }
            }
            log.append(f"{roller.name} ビジネスセンター：施設交換が可能（UIで選択）")
    return pending

# ---- 1手番の収入解決（赤→青緑→紫） ----
def resolve_income(dice_sum: int, roller_idx: int, players: List[Player], log: List[str]) -> dict:
    process_red_income(dice_sum, roller_idx, players, log)       # 赤
    process_blue_green_income(dice_sum, roller_idx, players, log) # 青・緑
    pending = process_purple(dice_sum, roller_idx, players, log)  # 紫
    return pending

# ---- ビジネスセンターの交換処理 ----
def do_business_center_exchange(roller_idx: int, opponent_idx: int, give_card: str, take_card: str,
                                players: List[Player], log: List[str]) -> bool:
    a = players[roller_idx]
    b = players[opponent_idx]
    if give_card == take_card:
        return False
    if CARDS[give_card].color == "purple" or CARDS[take_card].color == "purple":
        return False
    if a.count(give_card) <= 0 or b.count(take_card) <= 0:
        return False
    a.remove_card(give_card, 1)
    b.remove_card(take_card, 1)
    a.add_card(take_card, 1)
    b.add_card(give_card, 1)
    log.append(f"ビジネスセンター交換：{players[roller_idx].name}（{give_card}→{take_card}）と {players[opponent_idx].name} を交換")
    return True

# ---- 建設可能かチェック ----
def can_build_establishment(p: Player, card_name: str, supply: Dict[str, int]) -> tuple[bool, str]:
    if card_name not in CARDS:
        return False, "未知のカード"
    if supply.get(card_name, 0) <= 0:
        return False, "サプライ在庫なし"
    card = CARDS[card_name]
    if card.color == "purple" and p.count(card_name) >= 1:
        return False, "紫カードは1人1件まで"
    if p.coins < card.cost:
        return False, "コイン不足"
    return True, ""

# ---- 建設実行 ----
def build_establishment(p: Player, card_name: str, supply: Dict[str, int], log: List[str]) -> bool:
    ok, reason = can_build_establishment(p, card_name, supply)
    if not ok:
        log.append(f"購入失敗：{card_name}（{reason}）")
        return False
    cost = CARDS[card_name].cost
    p.coins -= cost
    p.add_card(card_name, 1)
    supply[card_name] -= 1
    log.append(f"{p.name} が {card_name} を建設（-{cost}）")
    return True

# ---- ランドマーク ----
def can_build_landmark(p: Player, lm_name: str) -> tuple[bool, str]:
    if lm_name not in LANDMARK_COSTS:
        return False, "未知のランドマーク"
    if p.landmarks.get(lm_name, False):
        return False, "既に完成"
    cost = LANDMARK_COSTS[lm_name]
    if p.coins < cost:
        return False, "コイン不足"
    return True, ""

def build_landmark(p: Player, lm_name: str, log: List[str]) -> bool:
    ok, reason = can_build_landmark(p, lm_name)
    if not ok:
        log.append(f"ランドマーク建設失敗：{lm_name}（{reason}）")
        return False
    cost = LANDMARK_COSTS[lm_name]
    p.coins -= cost
    p.landmarks[lm_name] = True
    log.append(f"{p.name} が ランドマーク『{lm_name}』完成（-{cost}）")
    return True

# ---- 勝利 ----
def check_win_condition(p: Player) -> bool:
    return p.all_landmarks_built()

# ---- ゲーム開始 ----
def start_game(names: List[str]) -> tuple[List[Player], Dict[str, int]]:
    players = [Player(name=n) for n in names]
    # 初期施設：麦畑1、パン屋1
    for p in players:
        p.add_card("麦畑", 1)
        p.add_card("パン屋", 1)
    # サプライ初期化
    supply = dict(SUPPLY_INITIAL_COUNTS)
    return players, supply
