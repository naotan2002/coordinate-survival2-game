import streamlit as st
import random
import csv
import os
import pandas as pd

# --- 設定 ---
RANKING_FILE = "ranking.csv"
MAX_DISTANCE = 100
BASE_COST = 5
MOVE_LIMIT = 15

# --- クラス定義 ---
class EnemyBase:
    def __init__(self, coordinate, rank_name):
        self.coordinate = coordinate
        self.rank_name = rank_name
        self.is_active = True
        self.attack_range = random.randint(3, 8)

        if rank_name == "要塞(強)":
            self.loot_fuel = 60
            self.attack_power = 50
        elif rank_name == "駐屯地(中)":
            self.loot_fuel = 40
            self.attack_power = 30
        else: # 監視塔(小)
            self.loot_fuel = 20
            self.attack_power = 15

    def calculate_damage(self, player_x):
        distance = abs(self.coordinate - player_x)
        if distance == 0: return 0
        if distance < self.attack_range:
            damage_cap = self.attack_power // (2 ** (distance - 1))
        else:
            damage_cap = 0
        return random.randint(1, damage_cap) if damage_cap >= 1 else 0

# --- 関数: ゲーム初期化 ---
def init_game():
    st.session_state.fuel = 100
    st.session_state.current_x = 0
    st.session_state.grand_total_score = 0
    st.session_state.stage_num = 1
    st.session_state.game_over = False
    st.session_state.display_message = "ゲーム開始！移動距離を入力してください。" 
    st.session_state.logs = [] # ★履歴保存用リスト
    start_new_stage()

# --- 関数: ステージ開始 ---
def start_new_stage():
    st.session_state.stage_damage_taken = 0
    st.session_state.stage_looted_fuel = 0
    st.session_state.current_x = 0
    
    # 敵生成
    enemies = []
    ranks = ["要塞(強)", "駐屯地(中)", "監視塔(小)"]
    base_count = 3
    difficulty_add = (st.session_state.stage_num - 1) // 2 
    
    count_first = random.randint(base_count, base_count + 2) + difficulty_add
    locs_first = random.sample(range(1, 51), min(50, count_first))
    count_second = random.randint(base_count, base_count + 2) + difficulty_add
    locs_second = random.sample(range(51, 101), min(50, count_second))
    
    for loc in locs_first + locs_second:
        rank = random.choice(ranks)
        enemies.append(EnemyBase(loc, rank))
    
    st.session_state.enemies = enemies
    st.session_state.total_possible_fuel = sum(e.loot_fuel for e in enemies)
    
    # ログ記録
    start_msg = f"--- STAGE {st.session_state.stage_num} START (敵数: {len(enemies)}) ---"
    st.session_state.logs.append(start_msg)
    st.session_state.display_message = f"STAGE {st.session_state.stage_num} 開始！\nレーダー反応: {len(enemies)} 箇所の敵基地を検知。"

# --- 関数: ターン処理 ---
def process_turn(move_dist):
    # 今回のターンで起きたことをまとめるリスト
    turn_events = []
    
    # 移動処理
    st.session_state.current_x += move_dist
    if st.session_state.current_x < 0:
        st.session_state.current_x = 0
    
    move_cost = BASE_COST + abs(move_dist)
    st.session_state.fuel -= move_cost
    turn_events.append(f"移動: {move_dist} (コスト -{move_cost})")

    if st.session_state.fuel <= 0:
        end_game("燃料切れで移動できませんでした...")
        return

    # 敵処理
    active_enemies = [e for e in st.session_state.enemies if e.is_active]
    turn_damage = 0
    
    for enemy in active_enemies:
        dist = abs(st.session_state.current_x - enemy.coordinate)
        if dist == 0:
            st.session_state.fuel += enemy.loot_fuel
            st.session_state.stage_looted_fuel += enemy.loot_fuel
            enemy.is_active = False
            turn_events.append(f"★ {enemy.rank_name} 制圧! (+{enemy.loot_fuel})")
        else:
            dmg = enemy.calculate_damage(st.session_state.current_x)
            if dmg > 0:
                turn_damage += dmg
                direction = "前方" if enemy.coordinate > st.session_state.current_x else "後方"
                turn_events.append(f"！！敵襲！！ {direction}から -{dmg}")

    if turn_damage > 0:
        st.session_state.stage_damage_taken += turn_damage
        st.session_state.fuel -= turn_damage
        turn_events.append(f"警告: 計 -{turn_damage} ダメージ")
    else:
        # 特になにもなければ記録しない（移動ログだけ残る）
        pass

    # ★ログ履歴に追加（ターン数などの情報も含める）
    log_entry = f"[X={st.session_state.current_x} Fuel={st.session_state.fuel}] " + " / ".join(turn_events)
    st.session_state.logs.append(log_entry)

    # 画面上部のメインメッセージ更新
    st.session_state.display_message = "\n".join(turn_events) if turn_events else "異常なし"
    
    if st.session_state.fuel <= 0:
        end_game("ダメージにより燃料が尽きました...")
        return

    # クリア判定
    if st.session_state.current_x >= MAX_DISTANCE:
        stage_clear_process()

# --- 関数: ステージクリア処理 ---
def stage_clear_process():
    if st.session_state.total_possible_fuel > 0:
        score_looted = int((st.session_state.stage_looted_fuel / st.session_state.total_possible_fuel) * 10000)
    else:
        score_looted = 0
        
    calc_fuel = max(0, st.session_state.fuel)
    score_fuel = calc_fuel * 100
    score_coord = st.session_state.current_x * 100
    score_damage = st.session_state.stage_damage_taken
    
    stage_score = score_looted + score_fuel + score_coord - score_damage
    st.session_state.grand_total_score += stage_score
    
    msg = f"🎉 STAGE {st.session_state.stage_num} CLEAR! Score: {stage_score}"
    st.session_state.logs.append(msg) # ログにも保存
    
    st.session_state.display_message = msg + "\n次のステージへ進みます..."
    st.session_state.stage_num += 1
    
    start_new_stage()
    # start_new_stageでメッセージが上書きされるので、クリア情報をログの最新に表示させるために再セット
    st.session_state.display_message = msg + "\n\n" + st.session_state.display_message

# --- 関数: ゲームオーバー処理 ---
def end_game(reason):
    st.session_state.game_over = True
    st.session_state.game_over_reason = reason
    st.session_state.display_message = f"💀 GAME OVER: {reason}"
    st.session_state.logs.append(f"GAME OVER (Score: {st.session_state.grand_total_score})")

# --- 関数: ランキング保存 ---
def save_ranking(name):
    records = []
    if os.path.exists(RANKING_FILE):
        try:
            df = pd.read_csv(RANKING_FILE)
            records = df.to_dict('records')
        except:
            pass
            
    records.append({
        "Name": name,
        "Stage": st.session_state.stage_num,
        "Score": st.session_state.grand_total_score
    })
    
    df_new = pd.DataFrame(records)
    df_new = df_new.sort_values(by="Score", ascending=False)
    df_new.to_csv(RANKING_FILE, index=False)
    return df_new

# ==========================================
# メイン UI 構築
# ==========================================
st.set_page_config(page_title="座標サバイバル", layout="centered")

st.title("🚀 座標サバイバル WEB")

# セッション初期化
if 'fuel' not in st.session_state:
    init_game()

# --- 上部：ステータス ---
col1, col2, col3 = st.columns(3)
col1.metric("STAGE", st.session_state.stage_num)
col2.metric("燃料", st.session_state.fuel)
col3.metric("現在地", f"X={st.session_state.current_x}")

# --- 中央：直近メッセージ ---
st.info(st.session_state.display_message, icon="🤖")

st.write("---")

# --- 下部：操作エリア ---

if st.session_state.game_over:
    st.error(f"最終スコア: {st.session_state.grand_total_score}")
    with st.form("ranking_form"):
        name_input = st.text_input("名前を入力")
        submitted = st.form_submit_button("登録してランキングを見る")
        
        if submitted and name_input:
            save_ranking(name_input)
            st.success("登録完了！")
            if os.path.exists(RANKING_FILE):
                st.subheader("🏆 ランキング TOP 5")
                df_view = pd.read_csv(RANKING_FILE)
                st.table(df_view.head(5))
            
    if st.button("最初からやり直す"):
        init_game()
        st.rerun()

else:
    # 入力フォーム
    with st.form(key='move_form'):
        col_in1, col_in2 = st.columns([3, 1])
        with col_in1:
            move_val = st.number_input("移動距離 (-15 〜 +15)", 
                                     min_value=-MOVE_LIMIT, 
                                     max_value=MOVE_LIMIT, 
                                     value=5)
        with col_in2:
            st.write("") 
            st.write("") 
            submit_btn = st.form_submit_button("移動実行")
        
        if submit_btn:
            process_turn(int(move_val))
            st.rerun()

    # --- ★追加機能：過去履歴（ログ）表示エリア ---
    st.write("---")
    st.subheader("📜 通信ログ履歴")
    
    # heightを指定することで、画面が長くなりすぎず、スクロールして見れるようにする
    log_container = st.container(height=200)
    with log_container:
        # 新しい履歴が上に来るように reversed を使用
        if st.session_state.logs:
            for log in reversed(st.session_state.logs):
                st.text(log) # シンプルなテキストとして表示
        else:
            st.caption("履歴はまだありません")

    st.caption(f"現在の暫定スコア: {st.session_state.grand_total_score}")