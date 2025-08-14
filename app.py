# -*- coding: utf-8 -*-
import streamlit as st
import pandas as pd
from typing import List

from game_rules import Player, CARDS, LANDMARK_COSTS
import game_logic as gl

st.set_page_config(page_title="街コロ（Streamlit版）", layout="wide")

# ========= ユーティリティ =========
def init_state():
    st.session_state.setdefault("players", None)
    st.session_state.setdefault("supply", None)
    st.session_state.setdefault("turn", 1)
    st.session_state.setdefault("cur_idx", 0)
    st.session_state.setdefault("phase", "setup")  # setup | choose_dice | rolled | build | game_over
    st.session_state.setdefault("log", [])
    st.session_state.setdefault("dice_count", 1)
    st.session_state.setdefault("last_roll", [])
    st.session_state.setdefault("last_sum", None)
    st.session_state.setdefault("reroll_used", False)
    st.session_state.setdefault("pending", {})  # e.g., {"business_center": {...}}
    st.session_state.setdefault("extra_turn", False)
    st.session_state.setdefault("built_this_turn", False)

def log(msg: str):
    st.session_state.log.append(msg)

def players_df(players: List[Player]) -> pd.DataFrame:
    rows = []
    for i, p in enumerate(players):
        row = {
            "プレイヤー": p.name,
            "コイン": p.coins,
            "駅": "✅" if p.landmarks["駅"] else "—",
            "モール": "✅" if p.landmarks["ショッピングモール"] else "—",
            "遊園地": "✅" if p.landmarks["遊園地"] else "—",
            "電波塔": "✅" if p.landmarks["電波塔"] else "—",
        }
        # 主要施設の一部を可視化（必要なら列追加）
        for key in ["麦畑", "パン屋", "牛小屋", "森", "鉱山", "リンゴ園",
                    "コンビニエンスストア", "チーズ工場", "家具工場",
                    "野菜と果物の市場", "カフェ", "ハンバーガーショップ", "ピザ屋",
                    "放送局", "スタジアム", "ビジネスセンター"]:
            c = p.establishments.get(key, 0)
            if c:
                row[key] = c
        rows.append(row)
    return pd.DataFrame(rows)

def supply_df(supply: dict) -> pd.DataFrame:
    rows = []
    for name, card in CARDS.items():
        rows.append({
            "カード": name,
            "色": card.color,
            "コスト": card.cost,
            "起動目": ",".join(map(str, sorted(card.triggers))),
            "在庫": supply.get(name, 0),
        })
    return pd.DataFrame(rows)

def reset_for_next_turn():
    st.session_state.phase = "choose_dice"
    st.session_state.last_roll = []
    st.session_state.last_sum = None
    st.session_state.reroll_used = False
    st.session_state.pending = {}
    st.session_state.extra_turn = False
    st.session_state.built_this_turn = False

# ========= 初期化 =========
init_state()

# ========= サイドバー =========
st.sidebar.title("街コロ（基本）")
if st.session_state.players is None:
    st.sidebar.subheader("新規ゲーム")
    n_players = st.sidebar.number_input("人数", min_value=2, max_value=4, value=2, step=1)
    names = []
    with st.sidebar.expander("プレイヤー名", expanded=True):
        for i in range(n_players):
            names.append(st.text_input(f"プレイヤー{i+1}", value=f"Player{i+1}"))
    if st.sidebar.button("ゲーム開始", type="primary"):
        players, supply = gl.start_game(names)
        st.session_state.players = players
        st.session_state.supply = supply
        st.session_state.turn = 1
        st.session_state.cur_idx = 0
        st.session_state.phase = "choose_dice"
        st.session_state.log = [f"ゲーム開始：{', '.join(n for n in names)}"]
        reset_for_next_turn()
        st.rerun()
else:
    st.sidebar.subheader("現在の状況")
    p = st.session_state.players[st.session_state.cur_idx]
    st.sidebar.write(f"ターン: {st.session_state.turn}")
    st.sidebar.write(f"手番: {p.name}")
    if st.sidebar.button("リセット", help="最初からやり直し"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

# ========= メイン =========
st.title("街コロ（Streamlit）")

if st.session_state.players is None:
    st.info("左のサイドバーからゲームを開始してください。")
    st.stop()

players: List[Player] = st.session_state.players
supply: dict = st.session_state.supply
cur_idx: int = st.session_state.cur_idx
cur_player: Player = players[cur_idx]

# スコアボード
c1, c2 = st.columns([2, 1])
with c1:
    st.subheader("プレイヤー状況")
    st.dataframe(players_df(players), use_container_width=True, hide_index=True)

with c2:
    st.subheader("サプライ")
    st.dataframe(supply_df(supply), use_container_width=True, hide_index=True)

st.divider()

# ========= 手番フロー =========
phase = st.session_state.phase

# --- ダイス選択 ---
if phase == "choose_dice":
    st.subheader(f"手番：{cur_player.name}")
    # 駅ありなら 1or2 個 選択
    max_dice = 2 if cur_player.has_station() else 1
    st.session_state.dice_count = st.number_input("ダイス個数", 1, max_dice, value=max_dice)
    if st.button("ダイスを振る", type="primary"):
        dice, s = gl.roll_dice(st.session_state.dice_count)
        st.session_state.last_roll = dice
        st.session_state.last_sum = s
        st.session_state.phase = "rolled"
        log(f"{cur_player.name} のロール：{dice}（合計 {s}）")
        st.rerun()

# --- ロール後（振り直し or 収入解決） ---
elif phase == "rolled":
    dice = st.session_state.last_roll
    s = st.session_state.last_sum
    st.subheader(f"ロール結果：{dice}（合計 {s}）")
    cols = st.columns(3)
    with cols[0]:
        can_reroll = cur_player.has_radio() and not st.session_state.reroll_used
        if st.button("振り直し（電波塔）", disabled=not can_reroll):
            dice, s = gl.roll_dice(st.session_state.dice_count)
            st.session_state.last_roll = dice
            st.session_state.last_sum = s
            st.session_state.reroll_used = True
            log(f"{cur_player.name} が電波塔で振り直し：{dice}（合計 {s}）")
            st.rerun()
    with cols[1]:
        if st.button("収入を解決（赤→青緑→紫）", type="primary"):
            pending = gl.resolve_income(s, cur_idx, players, st.session_state.log)
            st.session_state.pending = pending
            st.session_state.phase = "build"
            # ゾロ目＆遊園地（2ダイス時）
            if st.session_state.dice_count == 2 and len(dice) == 2 and dice[0] == dice[1] and cur_player.has_amusement():
                st.session_state.extra_turn = True
                log(f"{cur_player.name}：ゾロ目で追加手番（遊園地）")
            st.rerun()
    with cols[2]:
        st.write("　")

# --- 建設フェイズ（1件のみ or スキップ） ---
elif phase == "build":
    st.subheader(f"建設フェイズ：{cur_player.name}（所持 {cur_player.coins}）")
    col_b1, col_b2 = st.columns(2)

    # ビジネスセンターの保留処理（任意）
    if "business_center" in st.session_state.pending:
        bc = st.session_state.pending["business_center"]
        st.info("ビジネスセンターが起動：施設1枚を相手と交換できます（任意）")
        opp_indices = bc["opponents"]
        opp_map = {i: players[i].name for i in opp_indices}
        opp_idx = st.selectbox("交換相手を選択", options=list(opp_map.keys()), format_func=lambda i: opp_map[i])
        give_choices = [n for n, c in cur_player.establishments.items() if c > 0 and CARDS[n].color != "purple"]
        take_choices = [n for n, c in players[opp_idx].establishments.items() if c > 0 and CARDS[n].color != "purple"]
        c1, c2, c3 = st.columns([1, 1, 1])
        with c1:
            give = st.selectbox("自分が渡す施設", options=give_choices)
        with c2:
            take = st.selectbox("相手から受け取る施設", options=take_choices)
        with c3:
            if st.button("交換を実行"):
                ok = gl.do_business_center_exchange(cur_idx, opp_idx, give, take, players, st.session_state.log)
                if ok:
                    # 1回きりとする
                    st.session_state.pending.pop("business_center", None)
                    st.rerun()

    with col_b1:
        st.markdown("**施設を1件建設**")
        buildables = [n for n in CARDS.keys()]
        chosen_card = st.selectbox("施設", options=buildables, index=buildables.index("パン屋") if "パン屋" in buildables else 0)
        if st.button("施設を建設"):
            if st.session_state.built_this_turn:
                st.warning("このターンは既に1件建設済みです。")
            else:
                ok = gl.build_establishment(cur_player, chosen_card, supply, st.session_state.log)
                if ok:
                    st.session_state.built_this_turn = True
                st.rerun()

    with col_b2:
        st.markdown("**ランドマークを1件完成**")
        lm_list = list(LANDMARK_COSTS.keys())
        chosen_lm = st.selectbox("ランドマーク", options=lm_list)
        if st.button("ランドマークを完成"):
            if st.session_state.built_this_turn:
                st.warning("このターンは既に1件建設済みです。")
            else:
                ok = gl.build_landmark(cur_player, chosen_lm, st.session_state.log)
                if ok:
                    st.session_state.built_this_turn = True
                st.rerun()

    st.markdown("---")
    c_end1, c_end2 = st.columns([1, 1])
    with c_end1:
        if st.button("建設スキップ / ターン終了", type="primary"):
            # 勝利判定
            if gl.check_win_condition(cur_player):
                st.session_state.phase = "game_over"
                log(f"🎉 勝者：{cur_player.name}（全ランドマーク完成）")
                st.rerun()
            # 追加手番がなければ次の人へ
            if st.session_state.phase != "game_over":
                if st.session_state.extra_turn:
                    log(f"{cur_player.name} の追加手番を続行")
                    st.session_state.extra_turn = False
                    reset_for_next_turn()
                else:
                    # 次の人
                    st.session_state.cur_idx = (st.session_state.cur_idx + 1) % len(players)
                    if st.session_state.cur_idx == 0:
                        st.session_state.turn += 1
                    reset_for_next_turn()
                st.rerun()
    with c_end2:
        st.write("　")

# --- ゲーム終了 ---
elif phase == "game_over":
    st.success(st.session_state.log[-1] if st.session_state.log else "ゲーム終了")
    if st.button("最初から"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

# ========= ログ =========
st.divider()
st.subheader("ログ")
for m in st.session_state.log[-200:]:
    st.write("• " + m)
