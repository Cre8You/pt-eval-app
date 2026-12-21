import streamlit as st
import streamlit.components.v1 as components
from google import genai
from google.genai import types as genai_types
import datetime
import hashlib
import time
from zoneinfo import ZoneInfo

from pt_app_utils import build_auto_download_html
from pt_app_utils import build_input_backup_text
from pt_app_utils import build_input_backup_file_name
from pt_app_utils import parse_input_backup_text
from pt_app_utils import is_backup_target_key
from pt_app_utils import build_reset_value
import copy
from pt_app_utils import build_output_download_text
from pt_app_utils import build_output_file_name
from pt_app_utils import classify_gemini_error
from pt_app_utils import build_balance_assessment_lines
from pt_app_utils import build_plan_translation_prompt
from pt_app_utils import build_pt_free_text
from pt_app_utils import build_output_quality_instruction
from pt_app_utils import find_instruction_leftovers
from pt_app_utils import split_check_items
from pt_app_utils import build_protocol_prompt
from pt_app_utils import build_protocol_section
from pt_app_utils import format_used_models
from pt_app_utils import resolve_protocol_start_date
from pt_app_utils import extract_grounding_sources
from pt_app_utils import PREFERRED_SEARCH_MODELS
from pt_app_utils import order_candidate_models
from pt_app_utils import order_paid_candidate_models
from pt_app_utils import generate_with_fallback
from pt_app_utils import list_generate_models
from pt_app_utils import summarize_gemini_error_detail
from pt_app_utils import build_text_table
from pt_app_utils import format_rom_table_cell
from pt_app_utils import format_mmt_table_cell
from pt_app_utils import insert_measurement_table
from pt_app_utils import MMT_TABLE_MARKER
from pt_app_utils import ROM_TABLE_MARKER
from pt_app_utils import format_mmt_prompt_item
from pt_app_utils import has_mmt_comparison_conflict
from pt_app_utils import MMT_COMPARISON_OPTIONS
from pt_app_utils import build_pt_free_text_instruction
from pt_app_utils import calculate_laxity_score
from pt_app_utils import calculate_sebt_anterior_asymmetry
from pt_app_utils import calculate_sebt_composite_score
from pt_app_utils import build_privacy_review_key
from pt_app_utils import detect_potential_personal_information
from pt_app_utils import extract_rehabilitation_plan_section
from pt_app_utils import format_grip_strength_items
from pt_app_utils import format_mmt_display_name
from pt_app_utils import format_measurement_value
from pt_app_utils import format_rom_display_name
from pt_app_utils import format_rom_measurement_help
from pt_app_utils import is_plan_translation_usable
from pt_app_utils import LAXITY_MAX_SCORE
from pt_app_utils import normalize_pt_free_text
from pt_app_utils import NECK_MMT_ITEMS
from pt_app_utils import PLAN_TRANSLATION_LANGUAGES
from pt_app_utils import response_may_be_blocked_by_safety
from pt_app_utils import ROM_MEASUREMENT_AXES
from pt_app_utils import ROM_REFERENCE_VALUES
from pt_app_utils import SEBT_ANTERIOR_ASYMMETRY_REFERENCE_CM
from pt_app_utils import SEBT_COMPOSITE_REFERENCE_PERCENT
from pt_app_utils import should_include_rom_value
from pt_app_utils import SINGLE_LEG_STANCE_REFERENCE_SECONDS
from pt_app_utils import summarize_free_text
from pt_app_utils import summarize_items
from pt_app_utils import TUG_REFERENCE_CUTOFF_SECONDS
from pt_app_utils import validate_ai_output
from pt_app_utils import BALANCE_EVALUATION_JOINTS
from pt_app_utils import LUMBAR_KEY_MUSCLES
from pt_app_utils import SEGMENT_REFLEXES
from pt_app_utils import SEGMENT_KEY_MUSCLES
from pt_app_utils import REFLEX_GRADE_OPTIONS
from pt_app_utils import format_reflex_prompt_items
from pt_app_utils import group_rom_items
from pt_app_utils import count_entered_values
from pt_app_utils import build_sit_to_stand_line

# アプリのバージョン情報
APP_VERSION = "1.12.1"
APP_UPDATED_DATE = "2026年12月22日"
APP_UPDATE_SUMMARY = "AIモデルが混雑しているときも自動で次のモデルへ切り替え・最新のFlashモデルを優先（v1.12.0：プロトコールの日付表示、足関節MMTに中殿筋、AIモデル表示）"

# ページ設定
st.set_page_config(page_title="理学療法評価AIアシスタント", layout="wide")

# 見やすさのための表示調整（診療の合間に素早く押せるよう、文字・ボタン・タブを大きめにする）
st.markdown(
    """
<style>
html, body, [data-testid="stAppViewContainer"] { font-size: 17px; }
[data-testid="stWidgetLabel"] p { font-size: 1.02rem; }
[data-testid="stCheckbox"] label p { font-size: 1.02rem; }
[role="tablist"] { gap: 0.4rem; flex-wrap: wrap; }
[data-testid="stTab"] {
    padding: 0.45rem 0.6rem;
    border-radius: 0.6rem 0.6rem 0 0;
    background-color: rgba(128, 128, 128, 0.08);
}
[data-testid="stTab"] p { font-size: 1.02rem; font-weight: 700; }
[data-testid="stTab"][aria-selected="true"] { background-color: rgba(255, 75, 75, 0.12); }
[data-testid="stButton"] button, [data-testid="stDownloadButton"] button { min-height: 3rem; font-size: 1.1rem; font-weight: 700; }
[data-testid="stButton"] button p, [data-testid="stDownloadButton"] button p { font-size: 1.1rem; font-weight: 700; }
[data-testid="stSidebar"] [data-testid="stButton"] button p { font-size: 1rem; }
</style>
""",
    unsafe_allow_html=True,
)

# 関節ごとの評価項目定義
JOINT_CONFIG = {
    "頸部": {
        "rom": ROM_REFERENCE_VALUES["頸部"],
        "mmt": list(NECK_MMT_ITEMS),
        "sensory": ["C5", "C6", "C7", "C8", "Th1"],
        "special": ["Cervical Flexion-Rotation Test", "Spurlingテスト(右)", "Spurlingテスト(左)", "Jacksonテスト(右)", "Jacksonテスト(左)", "頸椎牽引テスト", "Hoffmann反射", "Trömner反射", "足クローヌス", "Babinski反射", "Adsonテスト", "Wrightテスト", "Edenテスト", "ULTT1(正中神経)(右)", "ULTT1(正中神経)(左)", "肩外転テスト(右)", "肩外転テスト(左)", "Lhermitte徴候"],
        "check": ["前方頭位(FHP)", "胸椎後弯・肩甲骨外転位", "結髪動作困難"]
    },
    "腰部": {
        "rom": ROM_REFERENCE_VALUES["腰部"],
        # 後半の5筋は髄節レベルのキーマッスル（L2〜S1、LUMBAR_KEY_MUSCLES）
        "mmt": ["体幹屈筋群", "体幹伸筋群", "腹斜筋群", "大殿筋", "中殿筋", "大腿筋膜張筋", "腸腰筋", "大腿四頭筋", "前脛骨筋", "長母趾伸筋", "下腿三頭筋"],
        "sensory": ["L1", "L2", "L3", "L4", "L5", "S1", "S2"],
        "special": ["Active-SLR", "FNSテスト", "Kempテスト", "Newtonテスト", "Valsalvaテスト", "叩打痛", "SLRテスト(神経根)", "Bragardテスト", "Slumpテスト", "Gaenslenテスト", "Thigh thrustテスト", "Prone instability test"],
        "check": ["寝返り困難", "起き上がり困難", "立ち上がり困難", "長時間の座位困難", "間欠性跛行", "体幹の側方偏移"]
    },
    "肩関節": {
        "rom": ROM_REFERENCE_VALUES["肩関節"],
        "mmt": ["棘上筋", "棘下筋", "小円筋", "肩甲下筋", "三角筋(前・中・後)", "前鋸筋", "僧帽筋(上・中・下)"],
        "sensory": [],
        "special": ["Neerテスト", "Hawkins-Kennedy", "Drop Arm", "Painful arc(60-120°)", "Apprehension(前方)", "Apprehension(後方)", "Sulcus sign", "Speedテスト", "Yergasonテスト", "O'Brienテスト", "Belly press", "Lift-off", "External rotation lag sign", "Hornblower sign", "Crankテスト", "Horizontal adduction(肩鎖関節)"],
        "check": ["洗濯物を干す困難", "着替え困難", "洗髪・洗体困難"]
    },
    "肘関節": {
        "rom": ROM_REFERENCE_VALUES["肘関節"],
        "mmt": ["上腕二頭筋", "上腕三頭筋", "上腕筋", "腕橈骨筋", "円回内筋", "方形回内筋", "回外筋", "手関節伸筋", "手関節屈筋"],
        "sensory": [],
        "special": ["Thomsenテスト", "内側上顆炎テスト", "MCLストレス", "LCLストレス", "Tinelサイン(肘部管)", "Millsテスト", "中指伸展テスト", "Moving valgus stress test", "肘屈曲テスト(肘部管)", "Hookテスト"],
        "check": ["食事困難", "洗顔困難", "洗髪困難", "生理的外反の左右差"]
    },
    "手関節": {
        "rom": ROM_REFERENCE_VALUES["手関節"],
        "mmt": ["手関節屈筋", "手関節伸筋"],
        "sensory": [],
        "special": ["Phalenテスト", "逆Phalenテスト", "Tinelサイン(手根管)", "Tinelサイン(ギヨン管)", "Finkelsteinテスト", "Watsonテスト", "TFCC負荷テスト", "ピアノキーサイン", "Allenテスト", "Fromentサイン", "Carpal compression test", "Ulnar fovea sign"],
        "check": ["食事困難", "洗顔困難", "洗髪困難", "創部の癒着"]
    },
    "手指": {
        "rom": ROM_REFERENCE_VALUES["手指"],
        "mmt": ["骨間筋", "虫様筋"],
        "sensory": [],
        "special": ["Elsonテスト", "Bunnell-Littlerテスト", "Tinelサイン(指神経)", "Fromentサイン", "側方動揺性(MP/PIP/DIP)", "Perfect O sign(前骨間神経)", "Wartenberg徴候"],
        "check": ["ばね指(A1圧痛・弾発)", "マレット変形", "スワンネック変形", "ボタン穴変形", "ヘバーデン結節", "ブシャール結節", "浮腫・熱感", "食事困難", "書字困難"]
    },
    "股関節": {
        "rom": ROM_REFERENCE_VALUES["股関節"],
        "mmt": ["腸腰筋", "大殿筋", "中殿筋", "大腿筋膜張筋", "ハムストリングス"],
        "sensory": [],
        "special": ["FADIR", "後方インピンジメント", "FABER(Patrick)", "トレンデレンブルグ徴候", "デュシェンヌ徴候", "スクイーズテスト", "シットアップテスト", "アリスサイン", "テレスコーピング", "クレイグテスト", "Oberテスト", "Log rollテスト", "Stinchfieldテスト", "FAIRテスト(梨状筋)"],
        "check": ["逃避性歩行", "跛行", "分回し歩行", "靴下の着脱困難", "爪切り困難", "脚長差", "骨盤代償"]
    },
    "膝関節": {
        "rom": ROM_REFERENCE_VALUES["膝関節"],
        "mmt": ["大腿四頭筋", "ハムストリングス", "大腿筋膜張筋", "中殿筋"],
        "sensory": [],
        "special": ["前方引き出し", "後方引き出し", "Lachman", "ピボットシフト", "内側側方動揺", "外側側方動揺", "McMurray", "Apley", "膝蓋跳動", "Grindテスト", "Apprehension", "Wilsonテスト", "Thessalyテスト", "Dialテスト", "Nobleテスト"],
        "check": ["伸展ラグ", "Knee-in(スクワット)", "Knee-in(歩行)", "Lateral thrust", "階段昇降(下り)困難", "和式トイレ困難", "浮腫・熱感"]
    },
    "足関節": {
        "rom": ROM_REFERENCE_VALUES["足関節"],
        "mmt": ["前脛骨筋", "長腓骨筋", "短腓骨筋", "第三腓骨筋", "下腿三頭筋", "足趾屈筋", "足趾伸筋", "中殿筋"],
        "sensory": [],
        "special": ["前方引き出し(ATFL)", "内反ストレス(CFL)", "外反ストレス(三角靭帯)", "トンプソンテスト", "スクイーズ(脛腓)", "衝突試験", "Tinelサイン(足根管)", "モートンテスト", "Windlassテスト", "外旋ストレス(Kleiger)", "片脚Heel raise", "Silfverskiöldテスト"],
        "check": ["蹴り出しの弱さ", "扁平足", "外反母趾", "内反小趾", "Toe-out", "階段下り困難", "しゃがみ込み困難"]
    }
}

ROM_GROUP_BY_ITEM = {
    # 腰部は「体幹」「股関節」「膝関節」「足関節」に分けて表示する
    "腰部": {
        **{item: "体幹" for item in ("屈曲", "伸展", "右側屈", "左側屈", "右回旋", "左回旋")},
        **{item: "股関節" for item in ("股関節屈曲", "股関節伸展", "股関節外転", "股関節内転", "股関節外旋", "股関節内旋")},
        **{item: "膝関節" for item in ("膝関節屈曲", "膝関節伸展")},
        **{item: "足関節" for item in ("足関節背屈", "足関節底屈")},
    },
    "足関節": {
        **{item: "足関節" for item in ("背屈", "底屈")},
        **{item: "膝関節" for item in ("膝関節屈曲", "膝関節伸展")},
        "SLR": "その他",
    },
    # 頸部は「頸椎（正中で1つ）」と「肩甲帯（左右）」に分けて表示する
    "頸部": {
        **{item: "頸椎" for item in ("屈曲", "伸展", "右側屈", "左側屈", "右回旋", "左回旋", "CV角")},
        **{item: "肩甲帯" for item in ("肩甲帯屈曲", "肩甲帯伸展", "肩甲帯挙上", "肩甲帯引き下げ")},
    },
    "股関節": {
        **{item: "股関節" for item in ("屈曲", "伸展", "外転", "内転", "外旋", "内旋")},
        **{item: "膝関節" for item in ("膝関節屈曲", "膝関節伸展")},
        **{item: "足関節" for item in ("足関節背屈", "足関節底屈")},
        "SLR": "その他",
    },
    "膝関節": {
        **{
            item: "股関節"
            for item in (
                "股関節屈曲",
                "股関節伸展",
                "股関節外転",
                "股関節内転",
                "股関節外旋",
                "股関節内旋",
            )
        },
        **{item: "膝関節" for item in ("屈曲", "伸展")},
        **{item: "足関節" for item in ("足関節背屈", "足関節底屈")},
        "SLR": "その他",
    },
}

# スペシャルテストの説明文
SPECIAL_TEST_HELP = {
    # 頸部
    "Cervical Flexion-Rotation Test": "【方法】最大屈曲位で左右に回旋させる。【陽性】回旋角度の減少や頭痛誘発（上位頸椎障害）。",
    "Spurlingテスト(右)": "【方法】頭部を右側に側屈・伸展させ、下方に圧迫。【陽性】右側の上肢への放散痛（神経根症状）。",
    "Spurlingテスト(左)": "【方法】頭部を左側に側屈・伸展させ、下方に圧迫。【陽性】左側の上肢への放散痛（神経根症状）。",
    "Jacksonテスト(右)": "【方法】頭部を伸展位で下方に圧迫。【陽性】上肢への放散痛（神経根症状）。",
    "Jacksonテスト(左)": "【方法】頭部を伸展位で下方に圧迫。【陽性】上肢への放散痛（神経根症状）。",
    "頸椎牽引テスト": "【方法】頭部を上方に牽引する。【陽性】上肢の痛みやしびれが軽減。",
    "Hoffmann反射": "【方法】中指のDIP関節を掌屈させて弾く。【陽性】母指や示指が屈曲（病的反射）。",
    "Trömner反射": "【方法】中指の掌側からタッピングする。【陽性】母指などの屈曲（病的反射）。",
    "足クローヌス": "【方法】足関節を急に背屈させる。【陽性】律動的な底屈運動が続く（病的反射）。",
    "Babinski反射": "【方法】足底の外側から母趾球に向けて擦過する。【陽性】母趾の背屈と他趾の扇状開脚（病的反射）。",
    "Adsonテスト": "【方法】患側へ回旋・伸展し深吸気で息止め。【陽性】橈骨動脈の拍動減弱（斜角筋症候群）。",
    "Wrightテスト": "【方法】両上肢を挙上・外旋位にする。【陽性】橈骨動脈の拍動減弱（小胸筋症候群）。",
    "Edenテスト": "【方法】両肩を下方に引き下げる（胸を張る）。【陽性】橈骨動脈の拍動減弱（肋鎖症候群）。",
    # 腰部
    "Active-SLR": "【方法】背臥位で自力で下肢を挙上させる。【陽性】挙上困難や疼痛（骨盤帯の不安定性など）。",
    "FNSテスト": "【方法】腹臥位で膝90度屈曲し股関節を伸展。【陽性】大腿前面の放散痛（L2-L4神経根障害）。",
    "Kempテスト": "【方法】体幹を斜め後方に伸展・回旋させ圧迫。【陽性】下肢放散痛（神経根）または局所痛（椎間関節）。",
    "Newtonテスト": "【方法】腹臥位で仙腸関節部を圧迫する。【陽性】仙腸関節部の疼痛（仙腸関節障害）。",
    "Valsalvaテスト": "【方法】息をこらえて腹圧を高める（いきむ）。【陽性】腰痛や下肢の放散痛増悪（髄腔内圧上昇）。",
    "叩打痛": "【方法】棘突起などを軽く叩く。【陽性】局所の強い疼痛（圧迫骨折、感染などを疑う）。",
    # 肩関節
    "Neerテスト": "【方法】肩甲骨を固定し上肢を強制挙上。【陽性】肩峰下インピンジメントによる疼痛。",
    "Hawkins-Kennedy": "【方法】肩関節90度屈曲位で内旋を強制。【陽性】インピンジメントによる疼痛。",
    "Drop Arm": "【方法】他動で90度外転させ、ゆっくり下ろさせる。【陽性】保持できず腕が落ちる（腱板断裂）。",
    "Painful arc(60-120°)": "【方法】自動外転を行わせる。【陽性】60〜120度で痛みが出現（インピンジメント症候群）。",
    "Apprehension(前方)": "【方法】背臥位で肩関節外転・外旋を強制。【陽性】脱臼への不安感や抵抗（前方不安定性）。",
    "Apprehension(後方)": "【方法】屈曲・内旋位から後方に圧を加える。【陽性】不安感や抵抗（後方不安定性）。",
    "Sulcus sign": "【方法】上肢を下方に牽引する。【陽性】肩峰下に陥凹が出現（下方不安定性）。",
    "Speedテスト": "【方法】肘伸展・前腕回外位で屈曲に抵抗。【陽性】結節間溝部の疼痛（上腕二頭筋長頭腱炎）。",
    "Yergasonテスト": "【方法】肘90度屈曲位で回外と外旋に抵抗。【陽性】結節間溝部の疼痛（上腕二頭筋長頭腱炎）。",
    "O'Brienテスト": "【方法】90度屈曲・10度水平内転位で下方に抵抗。【陽性】内旋位のみで疼痛誘発（SLAP損傷など）。",
    # 肘関節
    "Thomsenテスト": "【方法】肘伸展位で手関節背屈に抵抗。【陽性】外側上顆部の疼痛（テニス肘）。",
    "内側上顆炎テスト": "【方法】肘伸展・前腕回外位で手関節掌屈に抵抗。【陽性】内側上顆部の疼痛（ゴルフ肘）。",
    "MCLストレス": "【方法】肘軽度屈曲位で外反ストレスを加える。【陽性】内側靭帯部の疼痛や動揺性。",
    "LCLストレス": "【方法】肘軽度屈曲位で内反ストレスを加える。【陽性】外側靭帯部の疼痛や動揺性。",
    "Tinelサイン(肘部管)": "【方法】肘部管（内側上顆の後方）を叩打。【陽性】尺骨神経領域への放散痛やしびれ。",
    # 手関節
    "Phalenテスト": "【方法】両手関節を最大掌屈位で約1分間保持。【陽性】正中神経領域のしびれ増悪（手根管症候群）。",
    "逆Phalenテスト": "【方法】両手関節を最大背屈位で約1分間保持。【陽性】正中神経領域のしびれ増悪（手根管症候群）。",
    "Tinelサイン(手根管)": "【方法】手関節の手根管部を叩打。【陽性】正中神経領域への放散痛やしびれ。",
    "Tinelサイン(ギヨン管)": "【方法】手関節の豆状骨橈側を叩打。【陽性】尺骨神経領域への放散痛やしびれ。",
    "Finkelsteinテスト": "【方法】母指を握り込み、手関節を尺屈させる。【陽性】橈骨茎状突起部の疼痛（ドケルバン病）。",
    "Watsonテスト": "【方法】舟状骨を圧迫しながら手関節を尺屈から橈屈。【陽性】クリック音や疼痛（舟状月状骨間の不安定性）。",
    "TFCC負荷テスト": "【方法】手関節を尺屈させ圧迫しながら回旋ストレス。【陽性】尺側部の疼痛やクリック（TFCC損傷）。",
    "ピアノキーサイン": "【方法】尺骨頭を掌側へ押圧する。【陽性】浮き上がるような動揺性（遠位橈尺関節不安定性）。",
    "Allenテスト": "【方法】橈尺両動脈を圧迫後、片方ずつ解除する。【陽性】血流の回復が遅延（動脈閉塞）。",
    "Fromentサイン": "【方法】紙を母指と示指で強くつまませる。【陽性】母指IP関節が屈曲する（尺骨神経麻痺）。",
    # 手指
    "Elsonテスト": "【方法】PIPを90度屈曲させPIP伸展に抵抗。【陽性】DIP関節が剛直になる（中央索断裂）。",
    "Bunnell-Littlerテスト": "【方法】MP伸展位と屈曲位でPIPを他動屈曲。【陽性】MP伸展位でPIP屈曲制限が強まる（内在筋拘縮）。",
    "Tinelサイン(指神経)": "【方法】指神経に沿って叩打する。【陽性】指先への放散痛やしびれ。",
    "側方動揺性(MP/PIP/DIP)": "【方法】各関節を伸展・屈曲位で側方へストレス。【陽性】動揺性がある（側副靭帯損傷）。",
    # 股関節
    "FADIR": "【方法】股関節屈曲・内転・内旋を強制。【陽性】鼠径部痛やクリック（前方インピンジメント）。",
    "後方インピンジメント": "【方法】股関節伸展・外旋を強制。【陽性】臀部痛やクリック（後方インピンジメント）。",
    "FABER(Patrick)": "【方法】屈曲・外転・外旋（あぐら）で膝を下方に押す。【陽性】股関節痛や仙腸関節痛。",
    "トレンデレンブルグ徴候": "【方法】片脚立位をとらせる。【陽性】遊脚側の骨盤が下がる（中殿筋の機能不全）。",
    "デュシェンヌ徴候": "【方法】歩行時または片脚立位を観察。【陽性】立脚側に体幹を傾斜させる（中殿筋機能低下）。",
    "スクイーズテスト": "【方法】両下肢の間に拳を挟み内転させる。【陽性】鼠径部や恥骨部の疼痛（グロインペインなど）。",
    "シットアップテスト": "【方法】背臥位から上体を起こす。【陽性】脚の長さの左右差が変化する（骨盤の傾斜・ねじれ）。",
    "アリスサイン": "【方法】背臥位で両膝を立てる。【陽性】膝の高さに左右差がある（脚長差や脱臼）。",
    "テレスコーピング": "【方法】背臥位で大腿骨を長軸方向に押し引きする。【陽性】大腿骨頭が浮き上がる異常な動き。",
    "クレイグテスト": "【方法】腹臥位膝90度屈曲で大転子が突出する内外旋角度を測定。【陽性】前捻角の異常。",
    # 膝関節
    "前方引き出し": "【方法】膝90度屈曲位で脛骨を前方に引き出す。【陽性】前方移動量が増大（ACL損傷）。",
    "後方引き出し": "【方法】膝90度屈曲位で脛骨を後方に押し込む。【陽性】後方移動量が増大（PCL損傷）。",
    "Lachman": "【方法】膝20〜30度屈曲位で脛骨を前方に引き出す。【陽性】前方移動量増大・終末感消失（ACL損傷）。",
    "ピボットシフト": "【方法】伸展位から内旋・外反ストレスを加え屈曲。【陽性】20〜30度で整復音やショック（ACL損傷）。",
    "内側側方動揺": "【方法】膝伸展・30度屈曲位で外反ストレスを加える。【陽性】内側裂隙の開大や疼痛（MCL損傷）。",
    "外側側方動揺": "【方法】膝伸展・30度屈曲位で内反ストレスを加える。【陽性】外側裂隙の開大や疼痛（LCL損傷）。",
    "McMurray": "【方法】膝最大屈曲から回旋ストレスを加え伸展。【陽性】クリック音や疼痛（半月板損傷）。",
    "Apley": "【方法】腹臥位膝90度屈曲で下腿を押し込みながら回旋。【陽性】膝関節痛の誘発（半月板損傷）。",
    "膝蓋跳動": "【方法】膝蓋上嚢から液を絞り込み膝蓋骨を押し込む。【陽性】膝蓋骨が大腿骨に当たる（関節内水腫）。",
    "Grindテスト": "【方法】膝伸展位で膝蓋骨を押し付け大腿四頭筋を収縮。【陽性】膝蓋大腿関節の疼痛。",
    "Apprehension": "【方法】膝軽度屈曲位で膝蓋骨を外側に押す。【陽性】脱臼への不安感や防御性収縮（膝蓋骨脱臼）。",
    "Wilsonテスト": "【方法】座位で下腿を内旋のまま自動伸展。【陽性】30度で疼痛が生じ外旋で消失（離断性骨軟骨炎）。",
    # 足関節
    "前方引き出し(ATFL)": "【方法】踵部を前方に引き出す。【陽性】距骨の前方移動量の増大（前距腓靭帯損傷）。",
    "内反ストレス(CFL)": "【方法】足関節底屈・中間位で内反ストレス。【陽性】外側靭帯部の疼痛や動揺性。",
    "外反ストレス(三角靭帯)": "【方法】足関節に外反ストレスを加える。【陽性】内側の疼痛や動揺性（三角靭帯損傷）。",
    "トンプソンテスト": "【方法】腹臥位で下腿三頭筋の筋腹をつまむ。【陽性】足関節の底屈が起こらない（アキレス腱断裂）。",
    "スクイーズ(脛腓)": "【方法】下腿中央部で脛骨と腓骨を両側から圧迫。【陽性】遠位脛腓関節部の疼痛（脛腓靭帯結合損傷）。",
    "衝突試験": "【方法】足関節を最大背屈または最大底屈させる。【陽性】関節前部または後部の疼痛（インピンジメント）。",
    "Tinelサイン(足根管)": "【方法】内果の後下方（足根管部）を叩打。【陽性】足底への放散痛やしびれ（足根管症候群）。",
    "モートンテスト": "【方法】足趾のMP関節を横方向から強く圧迫。【陽性】趾間などに激痛やしびれ（モートン病）。",
    # --- v1.6.0 追加分（内容は担当PTが確認すること） ---
    # 頸部
    "ULTT1(正中神経)(右)": "【方法】右肩甲帯下制・肩外転・手関節/手指伸展・前腕回外・肩外旋・肘伸展を順に加え、頸部側屈で感作。【陽性】右上肢の症状再現や左右差（神経組織の過敏性）。",
    "ULTT1(正中神経)(左)": "【方法】左肩甲帯下制・肩外転・手関節/手指伸展・前腕回外・肩外旋・肘伸展を順に加え、頸部側屈で感作。【陽性】左上肢の症状再現や左右差（神経組織の過敏性）。",
    "肩外転テスト(右)": "【方法】座位で右手掌を頭上に乗せる（Bakody徴候）。【陽性】右上肢の放散痛・しびれが軽減（頸椎神経根症）。",
    "肩外転テスト(左)": "【方法】座位で左手掌を頭上に乗せる（Bakody徴候）。【陽性】左上肢の放散痛・しびれが軽減（頸椎神経根症）。",
    "Lhermitte徴候": "【方法】座位で頸部を前屈させる。【陽性】脊柱や四肢に電撃様の放散感（脊髄症状を疑う）。",
    # 腰部
    "SLRテスト(神経根)": "【方法】背臥位で膝伸展のまま下肢を他動挙上。【陽性】30〜70°で下肢後面への放散痛（L5・S1神経根症状）。",
    "Bragardテスト": "【方法】SLRで症状が出た角度から少し下げ、足関節を背屈させる。【陽性】放散痛が再現（神経根症状の確認）。",
    "Slumpテスト": "【方法】端座位で体幹屈曲・頸部屈曲・膝伸展・足背屈を順に加え、頸部伸展で変化を見る。【陽性】症状再現と頸部伸展での軽減（神経組織の過敏性）。",
    "Gaenslenテスト": "【方法】背臥位で一側の股関節を最大屈曲、反対側の下肢を台の端から伸展させる。【陽性】仙腸関節部の疼痛（仙腸関節障害）。",
    "Thigh thrustテスト": "【方法】背臥位で股関節90°屈曲位とし、大腿長軸方向に後方へ圧を加える。【陽性】仙腸関節部の疼痛（仙腸関節障害）。",
    "Prone instability test": "【方法】腹臥位で上半身を台に乗せ足を床につけ腰椎に後前方圧、次に足を浮かせて同様に圧を加える。【陽性】足接地時のみ疼痛（腰椎の不安定性）。",
    # 肩関節
    "Belly press": "【方法】手掌を腹部に当て、肘を前方に保ったまま腹部を押させる。【陽性】肘が後方に落ち手関節屈曲で代償（肩甲下筋の機能低下）。",
    "Lift-off": "【方法】手背を腰部に当て、背中から手を浮かせさせる。【陽性】手を浮かせられない（肩甲下筋の機能低下）。",
    "External rotation lag sign": "【方法】肘90°屈曲で肩を他動で最大近く外旋させ保持させる。【陽性】保持できず内旋方向へ戻る（棘下筋・棘上筋の断裂）。",
    "Hornblower sign": "【方法】肩90°外転位で外旋に抵抗させる。【陽性】外旋できず手が口に近づくような代償（小円筋の機能低下）。",
    "Crankテスト": "【方法】肩160°挙上位で上腕骨長軸に圧を加えながら内外旋。【陽性】疼痛やクリック（関節唇損傷）。",
    "Horizontal adduction(肩鎖関節)": "【方法】肩90°屈曲位で他動的に水平内転させる。【陽性】肩鎖関節部の疼痛（肩鎖関節障害）。",
    # 肘関節
    "Millsテスト": "【方法】肘伸展・前腕回内・手関節掌屈位を他動でとらせる。【陽性】外側上顆部の疼痛（上腕骨外側上顆炎）。",
    "中指伸展テスト": "【方法】肘伸展位で中指の伸展に抵抗を加える。【陽性】外側上顆部の疼痛（上腕骨外側上顆炎）。",
    "Moving valgus stress test": "【方法】肩外転・外旋位で肘に外反ストレスを加えたまま屈曲位から素早く伸展。【陽性】70〜120°付近で内側の疼痛（内側側副靭帯損傷）。",
    "肘屈曲テスト(肘部管)": "【方法】肘最大屈曲・手関節背屈位を保持させる。【陽性】尺骨神経領域のしびれ出現・増悪（肘部管症候群）。",
    "Hookテスト": "【方法】肘90°屈曲・前腕回外位で、肘窩外側から指を引っかけ上腕二頭筋腱を触れる。【陽性】腱を触知できない（遠位上腕二頭筋腱断裂）。",
    # 手関節
    "Carpal compression test": "【方法】手根管部を母指で約30秒圧迫する（Durkanテスト）。【陽性】正中神経領域のしびれ出現・増悪（手根管症候群）。",
    "Ulnar fovea sign": "【方法】尺骨茎状突起と尺側手根屈筋腱の間（尺骨小窩）を圧迫。【陽性】圧痛（TFCC小窩部損傷・尺骨三角骨靭帯損傷）。",
    # 手指
    "Perfect O sign(前骨間神経)": "【方法】母指と示指で丸（OK）を作らせる。【陽性】母指IP・示指DIPが屈曲できず涙滴状になる（前骨間神経麻痺）。",
    "Wartenberg徴候": "【方法】手指を伸展・内転させる。【陽性】小指が外転位のまま内転できない（尺骨神経麻痺）。",
    # 股関節
    "Oberテスト": "【方法】側臥位で上側の股関節を外転・伸展位から下ろす（膝屈曲位）。【陽性】大腿が下りない（腸脛靭帯・大腿筋膜張筋の短縮）。",
    "Log rollテスト": "【方法】背臥位で下肢伸展位のまま大腿を他動で内外旋させる。【陽性】鼠径部痛やクリック（股関節内病変）。",
    "Stinchfieldテスト": "【方法】背臥位で膝伸展位のまま下肢を約30°挙上させ、大腿に抵抗を加える。【陽性】鼠径部痛（股関節内病変）。",
    "FAIRテスト(梨状筋)": "【方法】側臥位で股関節屈曲・内転・内旋を加える。【陽性】殿部痛や坐骨神経領域の症状（梨状筋症候群）。",
    # 膝関節
    "Thessalyテスト": "【方法】膝20°屈曲位の片脚立位で、体幹と膝を内外旋させる（検者が手を支える）。【陽性】関節裂隙の疼痛やロッキング感（半月板損傷）。",
    "Dialテスト": "【方法】腹臥位で膝30°・90°屈曲位にし、両足部を外旋させ左右差を見る。【陽性】30°のみ左右差10°以上で後外側支持機構損傷、両角度で後十字靭帯合併損傷を疑う。",
    "Nobleテスト": "【方法】背臥位で膝90°屈曲位から大腿骨外側上顆を圧迫しつつ伸展させる。【陽性】約30°で外側上顆部の疼痛（腸脛靭帯炎）。",
    # 足関節
    "Windlassテスト": "【方法】立位または非荷重で母趾MP関節を他動背屈させる。【陽性】足底腱膜部の疼痛再現（足底腱膜炎）。",
    "外旋ストレス(Kleiger)": "【方法】膝90°屈曲位で下腿を固定し、足部を外旋させる。【陽性】遠位脛腓関節部や内側の疼痛（脛腓靭帯結合・三角靭帯損傷）。",
    "片脚Heel raise": "【方法】片脚立位でつま先立ちを繰り返させる。【陽性】回数低下・左右差・疼痛（下腿三頭筋の機能低下、後脛骨筋腱機能不全など）。",
    "Silfverskiöldテスト": "【方法】膝伸展位と屈曲位で足関節背屈角度を比較する。【陽性】膝屈曲で背屈が改善すれば腓腹筋、変わらなければヒラメ筋・関節性の制限。"
}

FLEXIBILITY_TEST_HELP = {
    "FFD": "【方法】立位・両膝伸展位で体幹を前屈し、中指の先端と床の距離を測定する。【意義】体幹後面およびハムストリングスの柔軟性を評価。",
    "Thomasテスト": "【方法】背臥位で健側の股・膝を胸に付くよう最大屈曲させる。【陽性】患側の大腿が床から浮き上がる（腸腰筋の短縮）。",
    "Elyテスト": "【方法】腹臥位で他動的に膝を屈曲させる。【陽性】同側の骨盤が浮き上がり、股関節が屈曲する（大腿直筋の短縮）。",
    "90-90膝伸展テスト": "【方法】背臥位で股・膝90度屈曲位から膝を他動伸展。【陽性】完全伸展できず20度以上の制限がある（ハムストリングスの短縮）。",
    "SLR": "【方法】背臥位で膝を伸展したまま下肢を他動挙上する。【意義】ハムストリングスの短縮度合い、または神経根症状の有無を評価。"
}

LAXITY_BILATERAL_TESTS = {
    "手関節": "母指が前腕掌側につく",
    "肘関節": "肘過伸展15°以上",
    "肩関節": "背中で指が組める",
    "膝関節": "膝過伸展10°以上",
    "足関節": "足関節背屈45°以上",
}
LAXITY_BILATERAL_KEYS = {
    "手関節": "wrist",
    "肘関節": "elbow",
    "肩関節": "shoulder",
    "膝関節": "knee",
    "足関節": "ankle",
}

LAXITY_SINGLE_TESTS = {
    "脊柱": "立位体前屈で手掌全体が床につく",
    "股関節": "立位で股関節を外旋し、足先が180°以上開く",
}
LAXITY_SINGLE_KEYS = {
    "脊柱": "spine",
    "股関節": "hip",
}

GRIP_STRENGTH_JOINTS = {"頸部", "手関節", "手指"}
GENERATION_RESULT_STATE_KEY = "generation_result"
PENDING_AUTO_DOWNLOAD_STATE_KEY = "pending_auto_download"
JAPAN_TIMEZONE = ZoneInfo("Asia/Tokyo")


BACKUP_UPLOADER_KEY = "backup_uploader"
BACKUP_MESSAGE_STATE_KEY = "backup_load_message"
# 入力欄の初期値（最初に表示されたときの値）を覚えておき、リセットで元に戻すために使う
WIDGET_DEFAULTS_STATE_KEY = "_widget_defaults"
BACKUP_LOADED_KEYS_STATE_KEY = "_backup_loaded_keys"
RESET_CONFIRMING_STATE_KEY = "_reset_confirming"


def restore_input_defaults():
    """入力欄を初期値に戻す。

    st.session_state.clear() だと画面側に古い入力が残るため、各入力欄のキーへ初期値を「代入」して画面にも反映させる。
    """
    defaults = st.session_state.get(WIDGET_DEFAULTS_STATE_KEY, {})
    today = datetime.datetime.now(JAPAN_TIMEZONE).date()
    for key in list(st.session_state.keys()):
        key = str(key)
        if key.startswith(("privacy", "dates_confirmed")):
            st.session_state[key] = False  # 確認チェックは外す
        elif key.startswith("copy_paste_"):
            del st.session_state[key]
        elif is_backup_target_key(key):
            current_value = st.session_state[key]
            if key == "protocol_start_date":
                st.session_state[key] = None  # 起算日は空欄が初期値（今日を入れると誤った日付計算になる）
            elif isinstance(current_value, datetime.date):
                st.session_state[key] = today  # 日付は今日（日本時間）に戻す
            elif key in defaults:
                st.session_state[key] = copy.deepcopy(defaults[key])
            else:
                st.session_state[key] = build_reset_value(current_value, today)
    for key in (GENERATION_RESULT_STATE_KEY, PENDING_AUTO_DOWNLOAD_STATE_KEY, BACKUP_LOADED_KEYS_STATE_KEY):
        st.session_state.pop(key, None)


def reset_input_data():
    """「はい、リセットする」で実行（APIキーとモデル設定は残す）。"""
    restore_input_defaults()
    st.session_state[RESET_CONFIRMING_STATE_KEY] = False
    st.session_state["_reset_message"] = "入力データをリセットしました。"


def remember_input_defaults():
    """画面の最後に呼び、初めて表示された入力欄の値を初期値として覚える（読み込んだ値は除く）。"""
    defaults = st.session_state.setdefault(WIDGET_DEFAULTS_STATE_KEY, {})
    loaded_keys = st.session_state.get(BACKUP_LOADED_KEYS_STATE_KEY, set())
    for key in list(st.session_state.keys()):
        key = str(key)
        if is_backup_target_key(key) and key not in defaults and key not in loaded_keys:
            defaults[key] = copy.deepcopy(st.session_state[key])


def load_input_backup():
    """サイドバーの「読み込む」ボタンで実行（コールバックは画面を作る前に動くため、入力欄を安全に書き換えられる）。"""
    uploaded_file = st.session_state.get(BACKUP_UPLOADER_KEY)
    if uploaded_file is None:
        st.session_state[BACKUP_MESSAGE_STATE_KEY] = ("warning", "先に読み込むファイルを選んでください。")
        return
    try:
        text = uploaded_file.getvalue().decode("utf-8-sig")
        values, file_version = parse_input_backup_text(text)
    except UnicodeDecodeError:
        st.session_state[BACKUP_MESSAGE_STATE_KEY] = ("error", "文字コードを読み取れませんでした。このアプリで保存したファイルか確認してください。")
        return
    except ValueError as error:
        st.session_state[BACKUP_MESSAGE_STATE_KEY] = ("error", str(error))
        return
    # 今の入力を初期値に戻してから、ファイルの内容に置き換える（チェックの外し忘れなどを残さないため）
    restore_input_defaults()
    for key, value in values.items():
        st.session_state[key] = value
    st.session_state[BACKUP_LOADED_KEYS_STATE_KEY] = set(values.keys())
    message = f"入力内容を読み込みました（{len(values)}項目）。各タブの内容を確認してから生成してください。"
    if file_version and file_version != APP_VERSION:
        message += f"\n\n※別のバージョン（v{file_version}）で保存したファイルです。読み込めなかった項目がないか確認してください。"
    st.session_state[BACKUP_MESSAGE_STATE_KEY] = ("success", message)


def render_input_backup_download(panel, joint):
    """⑧・⑨に置く「入力内容をファイルに保存」ボタン。エラーで生成できなかったときの控え用。"""
    exported_at = datetime.datetime.now(JAPAN_TIMEZONE)
    st.download_button(
        "📄 入力内容をファイルに保存（エラー時の控え）",
        data=build_input_backup_text(st.session_state, APP_VERSION, exported_at).encode("utf-8-sig"),
        file_name=build_input_backup_file_name(joint, exported_at),
        mime="text/plain",
        on_click="ignore",
        key=f"download_backup_{panel}",
        use_container_width=True,
        help="今の入力内容をテキストファイルで保存します。サイドバーの「保存した入力内容を読み込む」で元に戻せます。",
    )
    st.caption(
        "保存したファイルには患者さんの評価内容が含まれます（APIキー・患者IDは含みません）。"
        "院内のPCにだけ保存し、使い終わったら削除してください。"
    )


def render_auto_download(download_html):
    """Run the download script in the main page so the browser does not treat it as an iframe download."""
    try:
        # iframe内のダウンロードはブラウザに止められやすいため、本体の画面で実行する
        st.html(download_html, unsafe_allow_javascript=True)
    except (TypeError, AttributeError):
        # unsafe_allow_javascript に未対応の古いStreamlitでは従来の方法を使う
        components.html(download_html, height=0)

st.title("🦴 Yudai式：AI理学療法アシスタント")
st.warning(
    "患者氏名、住所、電話番号、生年月日、保険証情報などの個人情報は入力しないでください。\n\n"
    "患者IDは院内確認用であり、Geminiへのプロンプトには送信されません。\n\n"
    "自由記載欄にも、個人を特定できる情報を入力しないでください。"
)

# --- サイドバー ---
with st.sidebar:
    # リセットは確認を1回はさむ（押し間違いで入力が消えないようにする）
    if not st.session_state.get(RESET_CONFIRMING_STATE_KEY):
        if st.button("🗑️ 入力データをリセット", use_container_width=True, key="btn_reset_start"):
            st.session_state[RESET_CONFIRMING_STATE_KEY] = True
            st.rerun()
    else:
        st.warning("入力した内容をすべて消します。よろしいですか？（APIキーとモデル設定は残ります）")
        reset_yes_column, reset_no_column = st.columns(2)
        with reset_yes_column:
            st.button("はい、リセット", type="primary", use_container_width=True, key="btn_reset_yes", on_click=reset_input_data)
        with reset_no_column:
            if st.button("キャンセル", use_container_width=True, key="btn_reset_no"):
                st.session_state[RESET_CONFIRMING_STATE_KEY] = False
                st.rerun()
    if st.session_state.get("_reset_message"):
        st.success(st.session_state.pop("_reset_message"))

    # 保存した入力内容の読み込み（ファイルを選んでからボタンを押す2段階にして、誤って上書きしないようにする）
    with st.expander("📂 保存した入力内容を読み込む", expanded=bool(st.session_state.get(BACKUP_MESSAGE_STATE_KEY))):
        st.file_uploader(
            "⑧・⑨の「入力内容をファイルに保存」で保存したファイル（.txt）",
            type=["txt"],
            key=BACKUP_UPLOADER_KEY,
        )
        st.button(
            "📥 この内容を読み込む（今の入力は上書きされます）",
            key="btn_load_backup",
            on_click=load_input_backup,
            use_container_width=True,
        )
        backup_message = st.session_state.pop(BACKUP_MESSAGE_STATE_KEY, None)
        if backup_message:
            getattr(st, backup_message[0])(backup_message[1])
        
    st.header("🔑 AI設定")
    gemini_key = st.text_input("Gemini APIキーを入力", type="password")
    
    # キーの種類でモデルの選び方を変える。どちらも「使えなければ次のモデルへ」自動で切り替わる
    KEY_TYPE_OPTIONS = {
        "無料キー（スタッフ用）": "free",
        "有料キー（課金設定あり）": "paid",
    }

    st.divider()
    st.header("🧠 モデル設定")
    selected_label = st.radio("APIキーの種類", list(KEY_TYPE_OPTIONS.keys()), index=0)
    key_type = KEY_TYPE_OPTIONS[selected_label]
    if key_type == "paid":
        st.caption("高性能なPro系モデルから順に試し、使えなければFlash系へ自動で切り替えます。")
    else:
        st.caption("無料枠で使えるFlash系モデルを新しい順に試し、使えなければ自動で切り替えます。")
    with st.expander("モデルを指定する（上級者向け・通常は空欄）"):
        manual_model = st.text_input(
            "モデル名",
            "",
            placeholder="例：gemini-2.5-flash",
            help="入力したモデルを最初に試し、使えなければ自動で他のモデルに切り替えます。",
        ).strip()
            
    st.divider()
    st.header("📋 基本設定")
    patient_id = st.text_input("患者ID", "000000")
    joint = st.selectbox("評価する部位を選択", list(JOINT_CONFIG.keys()), key="joint")
    diagnosis = st.text_input(
        "病名を入力（必須）",
        "",
        placeholder="例：腰椎椎間板ヘルニア",
        key="diagnosis",
    )
    # 職業は目標設定や参加制限の検討に使う。Geminiへ送るため、勤務先名などは書かない
    occupation = st.text_input(
        "職業（任意）",
        "",
        placeholder="例：事務職（デスクワーク中心）",
        key="occupation",
        help=(
            "職種や仕事内容がわかる程度で入力してください。"
            "例：事務職（デスクワーク中心）、建設業（重量物の運搬あり）、介護職、"
            "主婦・主夫、学生（部活動：サッカー）、無職。"
            "会社名・学校名・店舗名など、個人の特定につながる情報は書かないでください。"
        ),
    )
    st.caption("職業欄には会社名・学校名などは書かず、職種や仕事内容だけを入力してください。")

    # 初期値は日本時間の今日（サーバーはUTCのため）。保存した入力を読み込めるよう、キーで管理する
    st.session_state.setdefault("onset_date", datetime.datetime.now(JAPAN_TIMEZONE).date())
    st.session_state.setdefault("rehab_start_date", datetime.datetime.now(JAPAN_TIMEZONE).date())
    onset_date = st.date_input("発症日", key="onset_date")
    rehab_start_date = st.date_input("リハ開始日", key="rehab_start_date")
    st.caption(
        "発症日・リハ開始日の初期値は今日です。期限計算に使うため、必ず確認してください。\n\n"
        f"標準算定期限：{(onset_date + datetime.timedelta(days=149)).strftime('%Y/%m/%d')}"
        "（発症日＋149日）\n\n"
        f"リハビリ期限：{(rehab_start_date + datetime.timedelta(days=149)).strftime('%Y/%m/%d')}"
        "（リハ開始日＋149日）"
    )

    if joint in ["頸部"]:
        side = "両側"
        sides_to_eval = ["右", "左", "正中"]
    elif joint == "腰部":
        side = "両側"
        sides_to_eval = ["右", "左", "正中"]
    else:
        side = "両側"
        sides_to_eval = ["右", "左"]

    st.divider()
    st.header("💾 出力の保存")
    auto_download_enabled = st.checkbox(
        "生成と同時にテキストファイルを自動保存する",
        value=True,
        key="auto_download_enabled",
        help=(
            "生成が終わると、出力内容をテキストファイルとしてPCへダウンロードします。"
            "患者IDや氏名はファイルに含めません。保存したファイルは院内の規程に沿って管理してください。"
        ),
    )

    st.divider()
    st.caption(f"Version {APP_VERSION}")
    st.caption(f"最終更新：{APP_UPDATED_DATE}")
    st.caption(APP_UPDATE_SUMMARY)

# --- メインエリア：評価入力 ---
st.header(f"【{joint}】の評価入力")

# 入力項目が多いため、診療の合間でも目的の欄にすぐ移動できるようタブで区切る
# （タブを切り替えても入力内容は保持される）
tab_pain, tab_rom, tab_strength, tab_balance, tab_sensory, tab_adl, tab_info, tab_consider, tab_plan_update = st.tabs(
    [
        "① 疼痛",
        "② ROM＆弛緩性",
        "③ 筋力・MMT",
        "④ バランス",
        "⑤ 感覚・テスト",
        "⑥ 動作・ADL",
        "⑦ 情報",
        "⑧ 考察・生成",
        "⑨ 計画書更新",
    ]
)

with tab_pain:
    # 疼痛（NRS）
    st.subheader("⚡ 疼痛 (NRS 0-10)")
    c_nrs1, c_nrs2, c_nrs3, _ = st.columns([1, 1, 1, 3])

    # 💡【修正】この1行を復活させました！
    nrs_options = list(range(11))

    with c_nrs1: nrs_rest = st.selectbox("安静時NRS", nrs_options, index=0, key="nrs_rest")
    with c_nrs2: nrs_night = st.selectbox("夜間時NRS", nrs_options, index=0, key="nrs_night")
    with c_nrs3: nrs_move = st.selectbox("動作時NRS", nrs_options, index=0, key="nrs_move")

    pain_notes = st.text_area("疼痛に関する特記事項（部位、性質、放散痛など）", height=80, placeholder="例：右L5領域から下腿外側にかけての放散痛あり。", key="pain_notes")

    st.divider()

    rom_results = {s: {} for s in sides_to_eval}
    rom_pain_results = {s: {} for s in sides_to_eval}
    endfeel_results = {s: {} for s in sides_to_eval}
    mmt_results = {s: {} for s in sides_to_eval}
    mmt_pain_results = {s: {} for s in sides_to_eval}  # MMT測定時の疼痛の有無
    sensory_results = {s: {} for s in sides_to_eval}
    special_results = {s: {} for s in sides_to_eval}
    check_results = {s: {} for s in sides_to_eval}

    needs_ef = joint not in ["頸部", "腰部"]
    EF_OPTIONS = ["骨", "靭帯", "筋", "軟部組織"]

    st.info("入力できたら、上の「② ROM＆弛緩性」タブへ進んでください。")

with tab_rom:
    # ROM入力
    st.subheader("📐 関節可動域 (ROM)")
    st.caption(
        "括弧内は、日本リハビリテーション医学会ほか"
        "『関節可動域表示ならびに測定法（2022年4月改訂）』による参考可動域です。"
        "正常・異常を断定する値ではなく、年齢、性別、測定肢位、左右差などを含めて判断してください。"
        "各入力欄の（?）に基本軸・移動軸を表示しています。"
    )
    rom_axes_rows = [
        f"| {item} | {format_measurement_value(ref)}° | {axes[0]} | {axes[1]} |"
        for item, ref in JOINT_CONFIG[joint]["rom"].items()
        if ref is not None and (axes := ROM_MEASUREMENT_AXES.get(joint, {}).get(item))
    ]
    if rom_axes_rows:
        with st.expander("📏 参考可動域・基本軸・移動軸の一覧"):
            st.markdown(
                "| 項目 | 参考可動域 | 基本軸 | 移動軸 |\n|---|---|---|---|\n"
                + "\n".join(rom_axes_rows)
            )
    def render_rom_item(item, ref):
        """ROMの1項目（測定値・疼痛・End-Feel）を表示し、入力値を結果の辞書へ入れる。"""
        rom_display_name = format_rom_display_name(item, ref)
        rom_help = format_rom_measurement_help(ref, ROM_MEASUREMENT_AXES.get(joint, {}).get(item))
        # 頸椎は正中で1つ、肩甲帯は左右で測定する
        is_median_item = (joint == "腰部" and item in ["屈曲", "伸展", "右側屈", "左側屈", "右回旋", "左回旋"]) or (
            joint == "頸部" and not item.startswith("肩甲帯")
        )
    
        if is_median_item:
            if needs_ef:
                c_val, c_pain, c_ef, _ = st.columns([1.5, 1.1, 2.5, 2.7])
                with c_val: rom_results["正中"][item] = st.number_input(rom_display_name, value=None, step=1, format="%d", placeholder="未測定", key=f"c_{item}", help=rom_help)
                with c_pain:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    rom_pain_results["正中"][item] = st.checkbox("疼痛あり", key=f"cpain_{item}")
                with c_ef:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    endfeel_results["正中"][item] = st.multiselect("End-Feel", EF_OPTIONS, key=f"ef_c_{item}", label_visibility="collapsed", placeholder="EFを選択")
            else:
                c_val, c_pain, _ = st.columns([1.5, 1.1, 5.4])
                with c_val: rom_results["正中"][item] = st.number_input(rom_display_name, value=None, step=1, format="%d", placeholder="未測定", key=f"c_{item}", help=rom_help)
                with c_pain:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    rom_pain_results["正中"][item] = st.checkbox("疼痛あり", key=f"cpain_{item}")
        elif side == "両側":
            if needs_ef:
                cr_val, cr_pain, cr_ef, cl_val, cl_pain, cl_ef, _ = st.columns([1.5, 1.1, 2.3, 1.5, 1.1, 2.3, 0.2])
                if item == "内旋(結帯)":
                    opts = ["Th4-8", "Th9-12", "L1-5", "仙骨", "腸骨"]
                    with cr_val: rom_results["右"][item] = st.selectbox(f"【右】{rom_display_name}", opts, index=None, key=f"r_{item}", placeholder="未測定")
                    with cl_val: rom_results["左"][item] = st.selectbox(f"【左】{rom_display_name}", opts, index=None, key=f"l_{item}", placeholder="未測定")
                else:
                    with cr_val: rom_results["右"][item] = st.number_input(f"【右】{rom_display_name}", value=None, step=1, format="%d", placeholder="未測定", key=f"r_{item}", help=rom_help)
                    with cl_val: rom_results["左"][item] = st.number_input(f"【左】{rom_display_name}", value=None, step=1, format="%d", placeholder="未測定", key=f"l_{item}", help=rom_help)
                with cr_pain:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    rom_pain_results["右"][item] = st.checkbox("疼痛あり", key=f"rpain_{item}")
                with cl_pain:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    rom_pain_results["左"][item] = st.checkbox("疼痛あり", key=f"lpain_{item}")
                with cr_ef:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    endfeel_results["右"][item] = st.multiselect("EF", EF_OPTIONS, key=f"ef_r_{item}", label_visibility="collapsed", placeholder="右EF")
                with cl_ef:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    endfeel_results["左"][item] = st.multiselect("EF", EF_OPTIONS, key=f"ef_l_{item}", label_visibility="collapsed", placeholder="左EF")
            else:
                cr_val, cr_pain, cl_val, cl_pain, _ = st.columns([1.5, 1.1, 1.5, 1.1, 2.8])
                if item == "内旋(結帯)":
                    opts = ["Th4-8", "Th9-12", "L1-5", "仙骨", "腸骨"]
                    with cr_val: rom_results["右"][item] = st.selectbox(f"【右】{rom_display_name}", opts, index=None, key=f"r_{item}", placeholder="未測定")
                    with cl_val: rom_results["左"][item] = st.selectbox(f"【左】{rom_display_name}", opts, index=None, key=f"l_{item}", placeholder="未測定")
                else:
                    with cr_val: rom_results["右"][item] = st.number_input(f"【右】{rom_display_name}", value=None, step=1, format="%d", placeholder="未測定", key=f"r_{item}", help=rom_help)
                    with cl_val: rom_results["左"][item] = st.number_input(f"【左】{rom_display_name}", value=None, step=1, format="%d", placeholder="未測定", key=f"l_{item}", help=rom_help)
                with cr_pain:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    rom_pain_results["右"][item] = st.checkbox("疼痛あり", key=f"rpain_{item}")
                with cl_pain:
                    st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                    rom_pain_results["左"][item] = st.checkbox("疼痛あり", key=f"lpain_{item}")


    # 関節ごとに折りたたみ（プルダウン）で表示する。
    # 評価部位の関節（膝関節なら膝関節、腰部なら体幹）と、すでに入力がある関節は開いた状態にし、
    # 入力件数を見出しに出す（折りたたんでも入力内容は保持される）
    rom_items = JOINT_CONFIG[joint]["rom"]
    rom_groups = group_rom_items(list(rom_items), ROM_GROUP_BY_ITEM.get(joint, {}), joint)
    group_names = [name for name, _ in rom_groups]
    main_rom_group = joint if joint in group_names else group_names[0]
    for rom_group, group_items in rom_groups:
        entered_count = count_entered_values(
            st.session_state,
            [f"{prefix}_{item}" for item in group_items for prefix in ("c", "r", "l")],
        )
        group_label = f"{rom_group}（{len(group_items)}項目"
        group_label += f"・入力{entered_count}件）" if entered_count else "）"
        with st.expander(group_label, expanded=rom_group == main_rom_group or entered_count > 0):
            for item in group_items:
                render_rom_item(item, rom_items[item])

    st.divider()

    # 関節弛緩性テスト
    st.subheader("🧬 関節弛緩性テスト")
    st.caption("東大式全身関節弛緩性テスト（7点満点）")

    laxity_area, _ = st.columns([3, 2], gap="small")
    with laxity_area:
        st.markdown("#### 左右評価項目")
        st.caption("該当する側にチェックしてください。片側につき0.5点です。")
        description_header, right_header, left_header = st.columns([5, 1, 1], gap="small")
        with description_header:
            st.markdown("**判定基準**")
        with right_header:
            st.markdown("**右**")
        with left_header:
            st.markdown("**左**")

        laxity_bilateral_results = {}
        for item, criterion in LAXITY_BILATERAL_TESTS.items():
            item_key = LAXITY_BILATERAL_KEYS[item]
            description_column, right_column, left_column = st.columns([5, 1, 1], gap="small")
            with description_column:
                st.markdown(f"**{item}**：{criterion}")
            with right_column:
                right_positive = st.checkbox(
                    f"{item} 右：該当する",
                    key=f"laxity_bilateral_{item_key}_right",
                    label_visibility="collapsed",
                )
            with left_column:
                left_positive = st.checkbox(
                    f"{item} 左：該当する",
                    key=f"laxity_bilateral_{item_key}_left",
                    label_visibility="collapsed",
                )
            laxity_bilateral_results[item] = {"右": right_positive, "左": left_positive}

        st.markdown("#### 単独評価項目")
        st.caption("脊柱と股関節は、それぞれ陽性で1点です。")
        laxity_single_results = {}
        for item, criterion in LAXITY_SINGLE_TESTS.items():
            item_key = LAXITY_SINGLE_KEYS[item]
            description_column, check_column = st.columns([5, 2], gap="small")
            with description_column:
                st.markdown(f"**{item}**：{criterion}")
            with check_column:
                laxity_single_results[item] = st.checkbox(
                    "該当する",
                    key=f"laxity_single_{item_key}",
                )

    laxity_score = calculate_laxity_score(laxity_bilateral_results, laxity_single_results)
    laxity_positive_items = []
    for item, side_results in laxity_bilateral_results.items():
        positive_sides = [side_name for side_name, is_positive in side_results.items() if is_positive]
        if len(positive_sides) == 2:
            laxity_positive_items.append(f"{item}両側")
        elif positive_sides:
            laxity_positive_items.append(f"{item}{positive_sides[0]}")
    for item, is_positive in laxity_single_results.items():
        if is_positive:
            laxity_positive_items.append(item)

    st.metric("関節弛緩性スコア", f"{laxity_score:.1f} / {LAXITY_MAX_SCORE:.1f}")
    st.divider()

    # 筋柔軟性テスト
    thomas_r = thomas_l = ely_r = ely_l = k_ext_r = k_ext_l = False
    slr_ang_r = slr_ang_l = ffd_val = None

    if joint == "腰部":
        st.subheader("🧘 筋柔軟性テスト")
        c_ffd, _ = st.columns([1, 3])
        with c_ffd:
            ffd_val = st.number_input("FFD (cm)", value=None, step=0.1, format="%.1f", placeholder="0.0", key="ffd_val", help=FLEXIBILITY_TEST_HELP["FFD"])
    
        col_flex_r, col_flex_l, _ = st.columns([1, 1, 1])
        with col_flex_r:
            st.write("『右』")
            thomas_r = st.checkbox("Thomasテスト (右)", key="thomas_r", help=FLEXIBILITY_TEST_HELP["Thomasテスト"])
            ely_r = st.checkbox("Elyテスト (右)", key="ely_r", help=FLEXIBILITY_TEST_HELP["Elyテスト"])
            k_ext_r = st.checkbox("90-90膝伸展テスト (右)", key="k_ext_r", help=FLEXIBILITY_TEST_HELP["90-90膝伸展テスト"])
            slr_ang_r = st.number_input("SLR角度 (右)", value=None, step=1, format="%d", placeholder="70", key="slr_ang_r", help=FLEXIBILITY_TEST_HELP["SLR"])
        with col_flex_l:
            st.write("『左』")
            thomas_l = st.checkbox("Thomasテスト (左)", key="thomas_l", help=FLEXIBILITY_TEST_HELP["Thomasテスト"])
            ely_l = st.checkbox("Elyテスト (左)", key="ely_l", help=FLEXIBILITY_TEST_HELP["Elyテスト"])
            k_ext_l = st.checkbox("90-90膝伸展テスト (左)", key="k_ext_l", help=FLEXIBILITY_TEST_HELP["90-90膝伸展テスト"])
            slr_ang_l = st.number_input("SLR角度 (左)", value=None, step=1, format="%d", placeholder="70", key="slr_ang_l", help=FLEXIBILITY_TEST_HELP["SLR"])
        st.divider()

    st.info("入力できたら、上の「③ 筋力・MMT」タブへ進んでください。")

with tab_strength:
    # MMT入力
    st.subheader("💪 徒手筋力テスト (MMT)")
    st.caption(
        "括弧内の髄節は主な神経根レベルの目安です。各筋は複数の神経根から支配を受けるため、"
        "感覚・反射・症状分布などを含めて総合的に判断してください。"
    )
    mmt_opts = ["0", "1", "2", "3-", "3", "3+", "4", "5"]
    mmt_comparisons = {}
    for item in JOINT_CONFIG[joint]["mmt"]:
        mmt_display_name = format_mmt_display_name(item)
        # 腰部は髄節レベルのキーマッスル（L2〜S1）を見出しで分け、レベルを筋名の前に出す
        if joint == "腰部" and item == JOINT_CONFIG["腰部"]["mmt"][0]:
            st.markdown("#### 体幹・殿部")
        if joint == "腰部" and item in LUMBAR_KEY_MUSCLES:
            if item == next(iter(LUMBAR_KEY_MUSCLES)):
                st.markdown("#### 髄節レベルのキーマッスル（L2〜S1）")
                st.caption("神経根症状の確認用です。L2 腸腰筋、L3 大腿四頭筋、L4 前脛骨筋、L5 長母趾伸筋、S1 下腿三頭筋。")
            mmt_display_name = f"{LUMBAR_KEY_MUSCLES[item]}：{mmt_display_name}"
        is_median_item = (joint == "腰部" and item in ["体幹屈筋群", "体幹伸筋群", "腹斜筋群"]) or (joint == "頸部" and item == "頚部伸筋群")
    
        if is_median_item:
            c1, c1_pain, _ = st.columns([1, 0.6, 2.4])
            with c1:
                mmt_results["正中"][item] = st.selectbox(mmt_display_name, mmt_opts, index=None, key=f"mc_{item}", placeholder="未測定")
            with c1_pain:
                st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                mmt_pain_results["正中"][item] = st.checkbox("疼痛あり", key=f"mcpain_{item}")
        elif side == "両側":
            # 右・左の間に、同じグレード内の左右差も表せる比較記号（＞・＝・＜）を置く
            # 各グレードの横に「疼痛あり」（測定時の疼痛）のチェックを置く
            c1, c1_pain, c_cmp, c2, c2_pain, _ = st.columns([1, 0.75, 0.55, 1, 0.75, 0.55])
            with c1: mmt_results["右"][item] = st.selectbox(f"【右】{mmt_display_name}", mmt_opts, index=None, key=f"mr_{item}", placeholder="未測定")
            with c1_pain:
                st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                mmt_pain_results["右"][item] = st.checkbox("疼痛あり", key=f"mrpain_{item}")
            with c_cmp:
                mmt_comparisons[item] = st.selectbox(
                    "右と左",
                    MMT_COMPARISON_OPTIONS,
                    index=None,
                    key=f"mcmp_{item}",
                    placeholder="－",
                    help="同じグレードでも左右差がある場合に選びます。例：右4＞左4（右のほうが強い）",
                )
            with c2: mmt_results["左"][item] = st.selectbox(f"【左】{mmt_display_name}", mmt_opts, index=None, key=f"ml_{item}", placeholder="未測定")
            with c2_pain:
                st.markdown("<div style='margin-top: 32px;'></div>", unsafe_allow_html=True)
                mmt_pain_results["左"][item] = st.checkbox("疼痛あり", key=f"mlpain_{item}")
            if has_mmt_comparison_conflict(
                mmt_results["右"][item], mmt_results["左"][item], mmt_comparisons[item]
            ):
                st.warning(f"{item}：グレードと「右と左」の記号が合っていません。確認してください。")

    grip_strength_r = grip_strength_l = None
    if joint in GRIP_STRENGTH_JOINTS:
        st.markdown("#### 握力")
        grip_right_column, grip_left_column, _ = st.columns([1, 1, 2])
        with grip_right_column:
            grip_strength_r = st.number_input(
                "右握力 (kg)",
                min_value=0.0,
                value=None,
                step=0.1,
                format="%.1f",
                placeholder="未測定",
                key="grip_strength_r",
            )
        with grip_left_column:
            grip_strength_l = st.number_input(
                "左握力 (kg)",
                min_value=0.0,
                value=None,
                step=0.1,
                format="%.1f",
                placeholder="未測定",
                key="grip_strength_l",
            )

    grip_strength_items = format_grip_strength_items(
        grip_strength_r,
        grip_strength_l,
    )

    st.info("入力できたら、上の「④ バランス」タブへ進んでください。")

with tab_balance:
    balance_evaluation_enabled = joint in BALANCE_EVALUATION_JOINTS
    if not balance_evaluation_enabled:
        st.info("バランス評価（TUG・片脚立位・SEBT）は、腰部・股関節・膝関節・足関節で入力できます。この部位では次のタブへ進んでください。")
    tug_seconds = None
    tug_condition = ""
    single_leg_stance_right = None
    single_leg_stance_left = None
    sebt_right_limb_length = None
    sebt_right_anterior = None
    sebt_right_posteromedial = None
    sebt_right_posterolateral = None
    sebt_left_limb_length = None
    sebt_left_anterior = None
    sebt_left_posteromedial = None
    sebt_left_posterolateral = None

    st.divider()

    if balance_evaluation_enabled:
        st.subheader("⚖️ バランス評価")
        with st.expander("TUG・片脚立位・SEBTを入力", expanded=True):
            st.markdown("#### TUG（Timed Up and Go Test）")
            tug_input_column, tug_condition_column = st.columns([1, 2], gap="small")
            with tug_input_column:
                tug_seconds = st.number_input(
                    "TUG（秒）",
                    min_value=0.0,
                    max_value=180.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_tug_seconds",
                    help=f"参考カットオフ：{TUG_REFERENCE_CUTOFF_SECONDS:.1f}秒",
                )
            with tug_condition_column:
                tug_condition = st.text_input(
                    "歩行補助具・介助条件（任意）",
                    placeholder="例：T字杖使用、見守り",
                    key="balance_tug_condition",
                )
            st.caption(
                "参考値は主に地域在住高齢者の転倒リスク評価で用いられる値です。"
                "年齢、疾患、術後時期、補助具や介助条件を含めて総合的に判断してください。"
            )

            st.markdown("#### 片脚立位時間（開眼）")
            single_right_column, single_left_column, _ = st.columns([1, 1, 2], gap="small")
            with single_right_column:
                single_leg_stance_right = st.number_input(
                    "片脚立位時間 右（秒）",
                    min_value=0.0,
                    max_value=60.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_single_leg_right",
                )
            with single_left_column:
                single_leg_stance_left = st.number_input(
                    "片脚立位時間 左（秒）",
                    min_value=0.0,
                    max_value=60.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_single_leg_left",
                )
            st.caption(
                "片脚立位時間は年齢や測定条件の影響を受けます。"
                f"{SINGLE_LEG_STANCE_REFERENCE_SECONDS:g}秒は高齢者の静的バランスを確認するための参考値であり、"
                "単独で正常・異常を判定しないでください。"
            )

            st.markdown("#### SEBT（3方向版）")
            sebt_right_column, sebt_left_column = st.columns(2, gap="small")
            with sebt_right_column:
                st.markdown("**右支持脚**")
                sebt_right_limb_length = st.number_input(
                    "右下肢長（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_right_limb_length",
                )
                sebt_right_anterior = st.number_input(
                    "右支持 前方最大到達距離（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_right_anterior",
                )
                sebt_right_posteromedial = st.number_input(
                    "右支持 後内側最大到達距離（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_right_posteromedial",
                )
                sebt_right_posterolateral = st.number_input(
                    "右支持 後外側最大到達距離（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_right_posterolateral",
                )
            with sebt_left_column:
                st.markdown("**左支持脚**")
                sebt_left_limb_length = st.number_input(
                    "左下肢長（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_left_limb_length",
                )
                sebt_left_anterior = st.number_input(
                    "左支持 前方最大到達距離（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_left_anterior",
                )
                sebt_left_posteromedial = st.number_input(
                    "左支持 後内側最大到達距離（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_left_posteromedial",
                )
                sebt_left_posterolateral = st.number_input(
                    "左支持 後外側最大到達距離（cm）",
                    min_value=0.0,
                    value=None,
                    step=0.1,
                    format="%.1f",
                    placeholder="未測定",
                    key="balance_sebt_left_posterolateral",
                )
            st.caption(
                f"Composite score {SEBT_COMPOSITE_REFERENCE_PERCENT:g}%および"
                f"前方到達左右差{SEBT_ANTERIOR_ASYMMETRY_REFERENCE_CM:g}cmは、"
                "主にスポーツ選手の下肢傷害リスク研究で用いられる参考値です。"
                "一般整形外科患者、高齢者、術後患者へ一律に適用せず、"
                "年齢・疾患・競技特性を含めて解釈してください。"
            )

    sebt_right_composite = calculate_sebt_composite_score(
        sebt_right_anterior,
        sebt_right_posteromedial,
        sebt_right_posterolateral,
        sebt_right_limb_length,
    )
    sebt_left_composite = calculate_sebt_composite_score(
        sebt_left_anterior,
        sebt_left_posteromedial,
        sebt_left_posterolateral,
        sebt_left_limb_length,
    )
    sebt_anterior_asymmetry = calculate_sebt_anterior_asymmetry(
        sebt_right_anterior,
        sebt_left_anterior,
    )
    balance_preview_lines = build_balance_assessment_lines(
        tug_seconds=tug_seconds,
        tug_condition=tug_condition,
        single_leg_right=single_leg_stance_right,
        single_leg_left=single_leg_stance_left,
        sebt_right_composite=sebt_right_composite,
        sebt_left_composite=sebt_left_composite,
        sebt_anterior_asymmetry=sebt_anterior_asymmetry,
    )
    balance_prompt_lines = build_balance_assessment_lines(
        tug_seconds=tug_seconds,
        tug_condition=tug_condition,
        single_leg_right=single_leg_stance_right,
        single_leg_left=single_leg_stance_left,
        sebt_right_composite=sebt_right_composite,
        sebt_left_composite=sebt_left_composite,
        sebt_anterior_asymmetry=sebt_anterior_asymmetry,
        include_references=True,
    )
    balance_measured = bool(balance_preview_lines)

    if balance_evaluation_enabled:
        if balance_prompt_lines:
            st.markdown("**参考判定**")
            for balance_line in balance_prompt_lines:
                st.write(f"・{balance_line}")
        else:
            st.caption("全項目未測定です。")
        st.divider()

    st.info("入力できたら、上の「⑤ 感覚・テスト」タブへ進んでください。")

with tab_sensory:
    # 腱反射（頸部・腰部のみ）。{"右": {反射名: グレード}, "左": {...}}
    segment_reflexes = SEGMENT_REFLEXES.get(joint, {})
    reflex_results = {"右": {}, "左": {}}
    # --- 感覚検査 ---
    if "sensory" in JOINT_CONFIG[joint] and JOINT_CONFIG[joint]["sensory"]:
        st.subheader("🪡 感覚・腱反射（髄節レベル別）")
        if joint == "頸部":
            with st.expander("📖 頸部のデルマトーム（知覚領域）を開く"):
                try:
                    st.image("dermatome1.jpg", width=400)
                except Exception:
                    st.warning("デルマトーム画像を読み込めませんでした。")
        elif joint == "腰部":
            with st.expander("📖 腰部のデルマトーム（知覚領域）を開く"):
                try:
                    st.image("dermatome2.jpg", width=400)
                except Exception:
                    st.warning("デルマトーム画像を読み込めませんでした。")
        # 髄節レベルごとに「感覚（デルマトーム）・腱反射・キーマッスル」を1行に並べる
        st.caption(
            "髄節レベルごとに、感覚異常がある側にチェックし、腱反射を選んでください。"
            "キーマッスルのMMTは「③ 筋力・MMT」で入力します。"
        )
        header_cols = st.columns([0.8, 0.9, 0.9, 1.8, 1.4, 1.4, 1.8])
        for header_col, header_text in zip(
            header_cols,
            ["レベル", "感覚 右", "感覚 左", "腱反射", "反射 右", "反射 左", "キーマッスル"],
        ):
            header_col.markdown(f"**{header_text}**")
        for sens in JOINT_CONFIG[joint]["sensory"]:
            c_lv, c_sr, c_sl, c_rf, c_rr, c_rl, c_km = st.columns([0.8, 0.9, 0.9, 1.8, 1.4, 1.4, 1.8])
            c_lv.markdown(f"**{sens}**")
            # キーは従来どおり（保存した入力の読み込みとの互換のため）
            with c_sr:
                sensory_results["右"][sens] = st.checkbox(f"{sens} 右 感覚異常", key=f"sens_右_{sens}", label_visibility="collapsed")
            with c_sl:
                sensory_results["左"][sens] = st.checkbox(f"{sens} 左 感覚異常", key=f"sens_左_{sens}", label_visibility="collapsed")
            reflex_name = segment_reflexes.get(sens)
            if reflex_name:
                c_rf.markdown(reflex_name)
                with c_rr:
                    reflex_results["右"][reflex_name] = st.selectbox(
                        f"{reflex_name} 右", REFLEX_GRADE_OPTIONS, index=None,
                        key=f"reflex_右_{reflex_name}", placeholder="未検査", label_visibility="collapsed",
                    )
                with c_rl:
                    reflex_results["左"][reflex_name] = st.selectbox(
                        f"{reflex_name} 左", REFLEX_GRADE_OPTIONS, index=None,
                        key=f"reflex_左_{reflex_name}", placeholder="未検査", label_visibility="collapsed",
                    )
            else:
                c_rf.markdown("－")
            c_km.markdown(SEGMENT_KEY_MUSCLES.get(sens, "－"))
        st.caption(
            "腱反射の髄節レベルは主な目安です（複数の神経根が関わります）。"
            "内側ハムストリングス反射は健常者でも出にくいことがあるため、左右差の参考にしてください。"
            "Hoffmann反射・Babinski反射などの病的反射は下の「スペシャルテスト」で入力します。"
        )
        st.divider()

    # --- スペシャルテスト ---
    st.subheader("🧪 スペシャルテスト")
    if side == "両側" and joint != "頸部":
        c_sp_r, c_sp_l = st.columns(2)
        with c_sp_r:
            st.write("『右』")
            for test in JOINT_CONFIG[joint]["special"]:
                help_text = SPECIAL_TEST_HELP.get(test, "")
                special_results["右"][test] = st.checkbox(f"【右】{test}", key=f"sp_右_{test}", help=help_text)
        with c_sp_l:
            st.write("『左』")
            for test in JOINT_CONFIG[joint]["special"]:
                help_text = SPECIAL_TEST_HELP.get(test, "")
                special_results["左"][test] = st.checkbox(f"【左】{test}", key=f"sp_左_{test}", help=help_text)
    else:
        c_sp = st.columns(3)
        for i, test in enumerate(JOINT_CONFIG[joint]["special"]):
            with c_sp[i % 3]:
                help_text = SPECIAL_TEST_HELP.get(test, "")
                special_results["正中"][test] = st.checkbox(f"{test}", key=f"sp_正中_{test}", help=help_text)
    st.divider()
    st.info("入力できたら、上の「⑥ 動作・ADL」タブへ進んでください。")

with tab_adl:
    # --- 動作観察（立ち上がり・片脚立位・歩行を枠で分ける） ---
    # 立ち上がりの観察項目は、立ち上がり動作の相（体幹前傾→殿部離床→伸展→立位保持）に沿って並べる
    # （Schenkman M, et al. Phys Ther. 1990;70(10):638-648 の相分けを参考）
    # 荷重の左右差は人工膝関節置換術後などで報告がある（Farquhar SJ, et al. Gait Posture. 2009;30(2):187-191）
    STS_COMMON_FINDINGS = {
        "sts_arm_support": "上肢の支持が必要（座面・膝・手すり）",
        "sts_trunk_flexion": "体幹前傾が不十分（重心の前方移動不足）",
        "sts_pelvis_posterior": "骨盤後傾位のまま立ち上がる",
        "sts_posterior_cog": "殿部離床時の後方重心・後方へのふらつき",
        "sts_momentum": "反動を使って立ち上がる",
        "motion_kito": "Knee-in Toe-out (KITO)",  # 従来からのキー（保存データとの互換のため変えない）
        "sts_extension_delay": "伸展相で股関節・体幹の伸展が遅れる",
        "sts_unstable": "立位直後のふらつき",
        "sts_multiple_trials": "複数回の試行が必要",
        "sts_pain": "立ち上がり時の疼痛",
    }
    STS_SIDE_FINDINGS = {"unload": "荷重回避（反対側へ偏位）"}
    # 片脚立位の観察項目（_r／_l をつけたキーで左右別に保存。前半4つは従来からのキー）
    SLS_FINDINGS = {
        "m_slr_pronation": "足部回内",
        "m_slr_post": "後方重心",
        "m_slr_toe": "足趾への荷重不足",
        "m_slr_arch": "内側アーチの低下",
        "m_slr_pelvis_drop": "遊脚側骨盤の下制（Trendelenburg様）",
        "m_slr_trunk_lean": "体幹の支持側への側屈（Duchenne様）",
        "m_slr_knee_in": "Knee-in",
        "m_slr_pain": "保持時の疼痛",
    }
    sts_common_checked = []
    sts_side_checked = {"右": [], "左": []}
    sls_checked = {"右": [], "左": []}
    sts_five_seconds = None
    sts_cs30_count = None
    sts_condition = ""
    motion_walking = ""
    if joint in ["腰部", "股関節", "膝関節", "足関節"]:
        st.subheader("👀 動作観察")

        with st.container(border=True):
            st.markdown("#### 🪑 立ち上がり")
            c_sts1, c_sts2, c_sts3 = st.columns([1, 1, 2])
            with c_sts1:
                sts_five_seconds = st.number_input(
                    "5回立ち上がり（秒）", min_value=0.0, max_value=120.0, value=None, step=0.1,
                    format="%.1f", placeholder="未測定", key="sts_five_seconds",
                    help="5回立ち上がりテスト（Five Times Sit to Stand Test）。腕を胸の前で組み、椅子から5回立ち座りする時間。",
                )
            with c_sts2:
                sts_cs30_count = st.number_input(
                    "CS-30（回）", min_value=0, max_value=60, value=None, step=1,
                    format="%d", placeholder="未測定", key="sts_cs30_count",
                    help="30秒椅子立ち上がりテスト。腕を胸の前で組み、30秒間に立ち上がれた回数。",
                )
            with c_sts3:
                sts_condition = st.text_input(
                    "条件（任意）", placeholder="例：座面高40cm、上肢使用なし",
                    key="sts_condition",
                )
            st.caption(
                "参考値は対象（地域在住高齢者、疾患、年齢）によって異なるため、アプリでは判定せず測定値のみ記録します。"
            )
            c_sts_common, c_sts_side = st.columns([1.5, 1.5])
            with c_sts_common:
                for state_key, label in STS_COMMON_FINDINGS.items():
                    if st.checkbox(label, key=state_key):
                        sts_common_checked.append(label)
            with c_sts_side:
                for side_name, suffix in (("右", "r"), ("左", "l")):
                    for finding_key, label in STS_SIDE_FINDINGS.items():
                        if st.checkbox(f"{side_name}下肢：{label}", key=f"sts_{finding_key}_{suffix}"):
                            sts_side_checked[side_name].append(label)

        with st.container(border=True):
            st.markdown("#### 🦩 片脚立位")
            st.caption("片脚立位時間は「④ バランス」で入力します。ここでは支持脚ごとの観察所見を選びます。")
            c_sls_r, c_sls_l = st.columns(2)
            for column, side_name, suffix in ((c_sls_r, "右", "r"), (c_sls_l, "左", "l")):
                with column:
                    st.write(f"『{side_name}支持』")
                    for state_key, label in SLS_FINDINGS.items():
                        if st.checkbox(label, key=f"{state_key}_{suffix}"):
                            sls_checked[side_name].append(label)

        with st.container(border=True):
            st.markdown("#### 🚶 歩行")
            motion_walking = st.text_area(
                "歩行に関する観察・特記事項", height=80,
                placeholder="例：右立脚期が短く、歩行時に股関節伸展代償としての腰椎前弯増強が見られる。",
                key="motion_walking",
            )
        st.divider()

    # --- ADL評価・観察項目 ---
    st.subheader("🚶 ADL評価・観察項目")
    if side == "両側" and joint not in ["腰部", "頸部"]:
        c_ch_r, c_ch_l = st.columns(2)
        with c_ch_r:
            st.write("『右』")
            for chk in JOINT_CONFIG[joint]["check"]:
                check_results["右"][chk] = st.checkbox(f"【右】{chk}", key=f"ch_右_{chk}")
        with c_ch_l:
            st.write("『左』")
            for chk in JOINT_CONFIG[joint]["check"]:
                check_results["左"][chk] = st.checkbox(f"【左】{chk}", key=f"ch_左_{chk}")
    else:
        c_ch = st.columns(3)
        for i, chk in enumerate(JOINT_CONFIG[joint]["check"]):
            with c_ch[i % 3]:
                check_results["正中"][chk] = st.checkbox(f"{chk}", key=f"ch_正中_{chk}")
    adl_notes = st.text_area("ADLに関する特記事項（その他の詳細など）", height=80, key="adl_notes")

    st.info("入力できたら、上の「⑦ 情報」タブへ進んでください。")

with tab_info:
    # 他部門・画像などの情報（問診と医師からの情報、MRI所見を分けて入力する）
    st.subheader("🗣️ 問診")
    interview_notes = st.text_area(
        "問診（主訴、経過、受傷機転、生活・仕事・スポーツでの困りごとなど）",
        height=110,
        key="info_interview",
        placeholder="例：2週間前から誘因なく右肩の痛みが出現。夜間に痛みで目が覚める。洗濯物を干す動作がつらい。",
    )
    st.subheader("👨‍⚕️ 医師より")
    doctor_notes = st.text_area(
        "医師からの指示・情報（診断、荷重・運動制限、注意事項など）",
        height=90,
        key="info_doctor",
        placeholder="例：右下肢は1/2PWBの指示あり。3週間は肩関節の自動運動を控える。",
    )
    st.subheader("🩻 MRI所見")
    mri_findings = st.text_area(
        "MRI所見（医師の読影結果・説明内容）",
        height=90,
        key="info_mri",
        placeholder="例：L4/5椎間板の後方突出あり（医師説明）。",
        help="医師の読影結果や説明を、そのまま入力してください。PTの推測による画像の解釈は書かないでください。",
    )
    st.subheader("🏥 その他の部門より（任意）")
    other_dept_info = st.text_area(
        "看護師・他部門からの共有事項",
        height=70,
        key="info_other_dept",
        placeholder="例：看護師より、夜間に不眠の訴えあり。",
    )
    st.divider()
    st.info("入力できたら、上の「⑧ 考察・生成」タブへ進んでください。毎月の計画書更新のときは「⑨ 計画書更新」で入力・生成できます。")

with tab_plan_update:
    # 毎月の計画書更新（再評価）用。入力がある場合だけ計画書更新モードで生成する
    st.subheader("🔄 計画書更新（再評価）")
    st.caption(
        "毎月の計画書更新のときだけ使います。前回以降のカルテ内容を貼り付けると、"
        "その内容から計画書を作成します（計画書更新モード）。初回評価のときは空欄のままにしてください。"
    )
    patient_change = st.text_area(
        "計画書更新用カルテ内容",
        height=260,
        key="plan_update_karte",
        placeholder="前回の計画書作成以降のカルテ内容を貼り付けてください。患者氏名などの個人情報は消してから貼り付けてください。",
    )
    if patient_change.strip():
        st.success("計画書更新モードで生成します。下の「生成開始」を押してください（⑧からも生成できます）。")

with tab_consider:
    if patient_change.strip():
        st.info("🔄 計画書更新モードです（⑨に入力があります）。初回評価を作る場合は⑨を空欄にしてください。")
    # 補足評価とPT推論は分けて入力し、Geminiへはそれぞれの見出しをつけて送る
    st.subheader("📝 補足評価")
    supplementary_evaluation = st.text_area(
        "項目にない評価結果・観察所見",
        height=110,
        key="pt_supplementary_evaluation",
        help="既存の項目にない評価結果、姿勢・動作・歩行の観察所見などを入力してください。該当する評価項目へ統合して出力します。",
    )
    st.subheader("🧠 PT推論")
    pt_reasoning = st.text_area(
        "PTの臨床推論（問題の原因仮説、評価結果どうしの関連など）",
        height=110,
        key="pt_reasoning",
        help="ここに書いた推論は、理学療法評価・優先的問題点・治療方針へ反映します。",
    )
    # PTが立てた目標。入力があれば計画書の短期・長期目標はこれをもとに作る
    st.subheader("🎯 目標")
    goal_short_column, goal_long_column = st.columns(2)
    with goal_short_column:
        short_term_goal = st.text_area(
            "短期目標（任意）",
            height=100,
            key="pt_short_term_goal",
            placeholder="例：2週間で夜間痛が消失し、洗濯物を干す動作が痛みなく行える",
            help="入力した場合は、計画書の【短期目標】をこの内容をもとに作成します。空欄ならAIが評価結果から作成します。",
        )
    with goal_long_column:
        long_term_goal = st.text_area(
            "長期目標（任意）",
            height=100,
            key="pt_long_term_goal",
            placeholder="例：3か月で仕事に痛みなく復帰する",
            help="入力した場合は、計画書の【長期目標】をこの内容をもとに作成します。空欄ならAIが評価結果から作成します。",
        )
    # --- プロトコール（任意）：キーワードがあれば、基準日時点の高エビデンスなプロトコールをWeb検索して追記 ---
    st.subheader("📚 プロトコール（任意）")
    protocol_keyword_column, protocol_start_column, protocol_date_column = st.columns([2, 1, 1])
    with protocol_keyword_column:
        protocol_keyword = st.text_input(
            "キーワード",
            key="protocol_keyword",
            placeholder="例：ACL再建術後、腱板修復術後、人工膝関節置換術後",
            help="空欄ならプロトコールは付けません。疾患名・術式など一般的な言葉だけを入力してください。",
        )
    with protocol_start_column:
        protocol_start_date = st.date_input(
            "起算日（手術日など）",
            value=None,
            key="protocol_start_date",
            help="手術日や受傷日を入れます。この日を0週として、プロトコールの週数に具体的な日付を付けます。空欄なら発症日を使います（術後のキーワードでは入力が必要です）。",
        )
    with protocol_date_column:
        protocol_base_date = st.date_input(
            "基準日",
            datetime.datetime.now(JAPAN_TIMEZONE).date(),
            key="protocol_base_date",
            help="この日の時点で公開されている情報だけを使うよう指示します。",
        )
    # 週数を日付に直すときの起算日（日付はアプリが計算し、起算日はGeminiへ送らない）
    protocol_day_zero, protocol_day_zero_label = resolve_protocol_start_date(
        protocol_keyword, protocol_start_date, onset_date
    )
    if protocol_keyword.strip():
        if protocol_day_zero is None:
            st.warning("術後のプロトコールに日付を付けるには、起算日に手術日を入れてください（空欄のままなら週数だけを表示します）。")
        else:
            st.caption(f"📅 {protocol_day_zero:%Y/%m/%d}（{protocol_day_zero_label}）を0週として、週数に日付を付けます。")
    st.caption(
        "Google検索にはキーワードと基準日だけを使い、患者さんの評価データや起算日は送りません。"
        f"検索は無料キーでも使える {PREFERRED_SEARCH_MODELS[0]} を優先して行います（無料枠は1日あたりの回数に上限があります）。"
    )

    # 既存の処理（プレビュー・個人情報チェック・指示文）は1つの自由記載として扱う
    pt_observation = build_pt_free_text(supplementary_evaluation, pt_reasoning)
    normalized_pt_observation = normalize_pt_free_text(pt_observation)
    st.divider()


# Geminiへ送るROM・MMT（プレビューと送信内容で同じリストを使う）
CONTRALATERAL_SIDE = {"右": "左", "左": "右"}
rom_prompt_items = []
for item, ref in JOINT_CONFIG[joint]["rom"].items():
    for s in sides_to_eval:
        value = rom_results[s].get(item)
        has_pain = bool(rom_pain_results[s].get(item))
        end_feel = endfeel_results[s].get(item) if needs_ef else None
        contralateral_side = CONTRALATERAL_SIDE.get(s)
        contralateral_value = (
            rom_results[contralateral_side].get(item) if contralateral_side else None
        )
        if not should_include_rom_value(
            value,
            ref,
            has_pain=has_pain,
            has_end_feel=bool(end_feel),
            contralateral_value=contralateral_value,
        ):
            continue
        pain_label = "（疼痛あり）" if has_pain else ""
        end_feel_label = f"[{'・'.join(end_feel)}]" if end_feel else ""
        side_label = "" if s == "正中" else s
        rom_prompt_items.append(
            f"{item}({side_label}{format_measurement_value(value)}{pain_label}{end_feel_label})"
        )

# 出力（カルテ）には神経支配（髄節）を入れないため、筋名のみで送信する
# ※入力画面のラベルには、測定時の目安として髄節を表示したまま
# 左右とも測定した筋は「棘上筋(右4＞左4)」のように1項目にまとめる
mmt_prompt_items = []
for item in JOINT_CONFIG[joint]["mmt"]:
    mmt_item_text = format_mmt_prompt_item(
        item,
        right=mmt_results.get("右", {}).get(item),
        left=mmt_results.get("左", {}).get(item),
        comparison=mmt_comparisons.get(item),
        median=mmt_results.get("正中", {}).get(item),
        # グレードを入れた筋だけ疼痛を反映する（未測定の筋のチェックは無視）
        right_pain=bool(mmt_pain_results.get("右", {}).get(item)),
        left_pain=bool(mmt_pain_results.get("左", {}).get(item)),
        median_pain=bool(mmt_pain_results.get("正中", {}).get(item)),
    )
    if mmt_item_text:
        mmt_prompt_items.append(mmt_item_text)
mmt_comparison_used = any(
    mmt_comparisons.get(item) and mmt_results.get("右", {}).get(item) and mmt_results.get("左", {}).get(item)
    for item in JOINT_CONFIG[joint]["mmt"]
)

# --- カルテに載せるROM・MMTの表（AIに書かせず、入力値からアプリが作る） ---
# 測定したすべての値を載せる（Geminiへの判断材料は上の絞り込み済みリストのまま）
rom_bilateral_rows = []
rom_median_rows = []
for item in JOINT_CONFIG[joint]["rom"]:
    if "正中" in rom_results and rom_results["正中"].get(item) not in (None, ""):
        rom_median_rows.append([
            item,
            format_rom_table_cell(
                rom_results["正中"].get(item),
                rom_pain_results["正中"].get(item),
                endfeel_results["正中"].get(item) if needs_ef else None,
            ),
        ])
    right_value = rom_results.get("右", {}).get(item)
    left_value = rom_results.get("左", {}).get(item)
    if right_value in (None, "") and left_value in (None, ""):
        continue
    rom_bilateral_rows.append([
        item,
        format_rom_table_cell(right_value, rom_pain_results["右"].get(item), endfeel_results["右"].get(item) if needs_ef else None),
        format_rom_table_cell(left_value, rom_pain_results["左"].get(item), endfeel_results["左"].get(item) if needs_ef else None),
    ])
rom_table_lines = build_text_table(["項目", "右", "左"], rom_bilateral_rows) + build_text_table(
    ["項目", "測定値"], rom_median_rows
)

mmt_bilateral_rows = []
mmt_median_rows = []
mmt_normal_items = []
for item in JOINT_CONFIG[joint]["mmt"]:
    if mmt_results.get("正中", {}).get(item) is not None:
        mmt_median_rows.append([
            item,
            format_mmt_table_cell(mmt_results["正中"][item], mmt_pain_results.get("正中", {}).get(item)),
        ])
        continue
    right_grade = mmt_results.get("右", {}).get(item)
    left_grade = mmt_results.get("左", {}).get(item)
    if right_grade is None and left_grade is None:
        continue
    right_pain = bool(mmt_pain_results.get("右", {}).get(item))
    left_pain = bool(mmt_pain_results.get("左", {}).get(item))
    # 左右ともMMT5（比較記号・疼痛なし）の筋は、低下所見が埋もれないよう表の下に1行でまとめる
    if right_grade == "5" and left_grade == "5" and not mmt_comparisons.get(item) and not (right_pain or left_pain):
        mmt_normal_items.append(item)
        continue
    row = [item, format_mmt_table_cell(right_grade, right_pain and right_grade is not None)]
    if mmt_comparison_used:
        comparison = mmt_comparisons.get(item) if right_grade and left_grade else None
        row.append(comparison or "")
    row.append(format_mmt_table_cell(left_grade, left_pain and left_grade is not None))
    mmt_bilateral_rows.append(row)
mmt_table_lines = build_text_table(
    ["筋", "右", "比較", "左"] if mmt_comparison_used else ["筋", "右", "左"], mmt_bilateral_rows
) + build_text_table(["筋", "MMT"], mmt_median_rows)
if mmt_normal_items:
    mmt_table_lines.append(f"　その他（左右ともMMT5）：{'、'.join(mmt_normal_items)}")

# 腱反射（プレビューと送信内容で同じリストを使う）
reflex_prompt_items = format_reflex_prompt_items(reflex_results, segment_reflexes)

# 動作観察（立ち上がり・片脚立位・歩行）。プレビューと送信内容で同じリストを使う
motion_parts = []
if joint in ["腰部", "股関節", "膝関節", "足関節"]:
    sts_line = build_sit_to_stand_line(
        findings_common=sts_common_checked,
        findings_right=sts_side_checked["右"],
        findings_left=sts_side_checked["左"],
        five_times_seconds=sts_five_seconds,
        cs30_count=sts_cs30_count,
        condition=sts_condition,
    )
    if sts_line: motion_parts.append(f"立ち上がり:{sts_line}")
    if sls_checked["右"]: motion_parts.append("片脚立位(右支持):" + "・".join(sls_checked["右"]))
    if sls_checked["左"]: motion_parts.append("片脚立位(左支持):" + "・".join(sls_checked["左"]))
    if motion_walking: motion_parts.append(f"歩行:{motion_walking}")

motion_prompt_line = f"\n・動作観察：{' ／ '.join(motion_parts)}" if motion_parts else ""

# Gemini送信内容の要約プレビュー
preview_rom_items = rom_prompt_items
preview_mmt_items = mmt_prompt_items
preview_special_items = [
    f"{test}" if s == "正中" else f"{test}({s})"
    for s in sides_to_eval
    for test, is_positive in special_results[s].items()
    if is_positive
]
# チェック項目は「ADL制限（〜困難）」と「観察所見（姿勢・変形・歩行など）」に分けて送る
checked_items_by_label = [
    (item, f"{item}" if s == "正中" else f"{item}({s})")
    for s in sides_to_eval
    for item, is_limited in check_results[s].items()
    if is_limited
]
adl_item_names, observation_item_names = split_check_items([item for item, _ in checked_items_by_label])
preview_adl_items = [label for item, label in checked_items_by_label if item in adl_item_names]
preview_observation_items = [
    label for item, label in checked_items_by_label if item in observation_item_names
]
laxity_preview = "、".join(laxity_positive_items) if laxity_positive_items else "特記なし"
laxity_prompt_result = "、".join(laxity_positive_items) if laxity_positive_items else "明らかな陽性所見なし"
if joint in GRIP_STRENGTH_JOINTS:
    grip_strength_preview = "、".join(grip_strength_items) if grip_strength_items else "未測定"
else:
    grip_strength_preview = "対象外"
balance_preview_block = ""
if balance_evaluation_enabled:
    balance_preview_items = balance_preview_lines or ["未測定"]
    balance_preview_block = "- **バランス評価**:\n" + "\n".join(
        f"  - {item}" for item in balance_preview_items
    ) + "\n"
reflex_preview_block = (
    f"- **腱反射**: {summarize_items(reflex_prompt_items)}\n" if segment_reflexes else ""
)
pt_free_text_preview = (
    summarize_free_text(pt_observation) if normalized_pt_observation else "入力なし"
)

def render_generation_panel(panel):
    """確認・生成・結果表示のまとまり。⑧（panel="consider"）と⑨（panel="plan"）の両方に置く。

    同じ画面に2回置くため、ボタンやチェックのキーには panel をつけて重ならないようにする。
    """
    if panel == "plan":
        st.divider()
        st.subheader("🚀 計画書更新の生成")
        if not patient_change.strip():
            st.info("上の欄にカルテ内容を入力してから「生成開始」を押してください。初回評価は「⑧ 考察・生成」で生成してください。")
    with st.expander("📋 Geminiへ送信する内容の要約を確認", expanded=(panel == "consider")):
        st.markdown(
            f"""
- **病名 / 評価部位**: {diagnosis} / {joint}
- **職業**: {summarize_free_text(occupation)}
- **疼痛**: 安静時{nrs_rest}、夜間時{nrs_night}、動作時{nrs_move}、特記：{summarize_free_text(pain_notes)}
- **ROM（参考値から5°以上の差、または疼痛・End-Feel・左右差あり）**: {summarize_items(preview_rom_items)}
- **MMT（測定値）**: {summarize_items(preview_mmt_items)}
- **握力**: {grip_strength_preview}
- **関節弛緩性**: {laxity_preview} / 合計{laxity_score:.1f}点
{balance_preview_block}{reflex_preview_block}- **動作観察**: {" ／ ".join(motion_parts) if motion_parts else "特記なし"}
- **陽性テスト**: {summarize_items(preview_special_items)}
- **ADL制限**: {summarize_items(preview_adl_items)} / 特記：{summarize_free_text(adl_notes)}
- **観察所見（姿勢・変形・歩行など）**: {summarize_items(preview_observation_items)}
- **問診**: {summarize_free_text(interview_notes)}
- **医師より**: {summarize_free_text(doctor_notes)}
- **MRI所見**: {summarize_free_text(mri_findings)}
- **その他の部門より**: {summarize_free_text(other_dept_info)}
- **補足評価・PT推論**: {pt_free_text_preview}
- **短期目標（PT入力）**: {summarize_free_text(short_term_goal) if short_term_goal.strip() else "入力なし（AIが作成）"}
- **長期目標（PT入力）**: {summarize_free_text(long_term_goal) if long_term_goal.strip() else "入力なし（AIが作成）"}
- **計画書更新用カルテ内容**: {summarize_free_text(patient_change)}
- **プロトコール検索**: {("キーワード「" + protocol_keyword.strip() + "」、基準日" + protocol_base_date.strftime("%Y/%m/%d")) if protocol_keyword.strip() else "なし"}
"""
        )

    privacy_scan_fields = {
        "病名": diagnosis,
        "職業": occupation,
        "疼痛の特記事項": pain_notes,
        "歩行の特記事項": motion_walking,
        "立ち上がりの条件": sts_condition,
        "TUGの歩行補助具・介助条件": tug_condition,
        "ADLの特記事項": adl_notes,
        "問診": interview_notes,
        "医師より": doctor_notes,
        "MRI所見": mri_findings,
        "その他の部門より": other_dept_info,
        "補足評価": supplementary_evaluation,
        "PT推論": pt_reasoning,
        "プロトコールのキーワード": protocol_keyword,
        "短期目標": short_term_goal,
        "長期目標": long_term_goal,
        "計画書更新用カルテ内容": patient_change,
    }
    privacy_findings = detect_potential_personal_information(privacy_scan_fields)
    privacy_findings_reviewed = False
    if privacy_findings:
        st.warning(
            "個人情報の可能性がある文字列を検知しました。内容を確認してください。\n\n"
            f"検知箇所: {', '.join(privacy_findings)}\n\n"
            "個人情報であれば削除してください。ROM表記（例：0-90-120）などの誤検知の場合は、"
            "下の確認にチェックを入れると送信できます。"
        )
        # 対象欄の文章が変わるたびにキーが変わり、確認チェックが外れる
        privacy_findings_reviewed = st.checkbox(
            "検知箇所を確認し、個人情報ではない（誤検知である）ことを確認しました",
            key=f"privacy_findings_reviewed_{panel}_{build_privacy_review_key(privacy_scan_fields)}",
        )

    # 発症日・リハ開始日の確認（初期値の今日のまま生成すると期限がずれるため）
    today_in_japan = datetime.datetime.now(JAPAN_TIMEZONE).date()
    date_order_invalid = rehab_start_date < onset_date
    if date_order_invalid:
        st.error("リハ開始日が発症日より前になっています。サイドバーの日付を確認してください。")
    dates_left_as_today = onset_date == today_in_japan or rehab_start_date == today_in_japan
    dates_confirmed = True
    if dates_left_as_today and not date_order_invalid:
        dates_confirmed = st.checkbox(
            "発症日またはリハ開始日が今日になっています。今日で正しいことを確認しました"
            "（標準算定期限・リハビリ期限の計算に使います）",
            key=f"dates_confirmed_{panel}",
        )

    # Gemini送信前の個人情報確認
    privacy_confirmed = st.checkbox(
        "Geminiへ送信する内容に、患者氏名・住所・電話番号・生年月日などの"
        "個人情報が含まれていないことを確認しました",
        key=f"privacy_confirmed_{panel}",
    )

    translation_language_label = st.selectbox(
        "計画書の翻訳言語",
        list(PLAN_TRANSLATION_LANGUAGES.keys()),
        index=0,
        help="日本語で生成した計画書部分だけを、選択した言語へ追加翻訳します。",
        key=f"translation_language_{panel}",
    )
    target_translation_language = PLAN_TRANSLATION_LANGUAGES[translation_language_label]

    # エラーで生成できなかったときに備えて、入力内容をファイルに控えられるようにする
    render_input_backup_download(panel, joint)

    # 実行ボタン
    if st.button("🚀 生成開始", type="primary", use_container_width=True, key=f"btn_generate_{panel}"):
        # 新しい生成を始めたら、前回の結果を残さない
        st.session_state.pop(GENERATION_RESULT_STATE_KEY, None)
        if panel == "plan" and not patient_change.strip():
            st.warning("「計画書更新用カルテ内容」が空欄です。上の欄にカルテ内容を貼り付けてから押してください。")
        elif not diagnosis.strip():
            st.error("病名が未入力です。サイドバーの「病名を入力（必須）」に入力してください。")
        elif date_order_invalid:
            st.error("リハ開始日が発症日より前になっています。サイドバーの日付を確認してください。")
        elif not dates_confirmed:
            st.warning("発症日・リハ開始日が今日のままです。正しい日付を入力するか、今日で正しければ確認のチェックを入れてください。")
        elif privacy_findings and not privacy_findings_reviewed:
            st.warning(
                "個人情報の可能性がある文字列を検知しました。内容を確認し、"
                "個人情報であれば削除してください。誤検知の場合は確認のチェックを入れてください。"
            )
        elif not privacy_confirmed:
            st.warning(
                "Geminiへ送信する前に、入力内容に個人情報が含まれていないことを"
                "確認し、チェックを入れてください。"
            )
        elif not gemini_key:
            st.error("Gemini APIキーが未入力です。サイドバーからAPIキーを入力してください。")
        else:
            std_deadline = onset_date + datetime.timedelta(days=149)
            rehab_deadline = rehab_start_date + datetime.timedelta(days=149)
            std_deadline_str = std_deadline.strftime("%Y/%m/%d")
            rehab_deadline_str = rehab_deadline.strftime("%Y/%m/%d")

            pain_str = f"安静時{nrs_rest}, 夜間時{nrs_night}, 動作時{nrs_move}"
            if pain_notes: pain_str += f"（特記：{pain_notes}）"

            rom_list = rom_prompt_items
            mmt_list = mmt_prompt_items

            special_pos = [f"{k}" if s == "正中" else f"{k}({s})" for s in sides_to_eval for k, v in special_results[s].items() if v]
            check_pos = [f"{k}" if s == "正中" else f"{k}({s})" for s in sides_to_eval for k, v in check_results[s].items() if v]
            sensory_pos = [f"{k}" if s == "正中" else f"{k}({s})" for s in sides_to_eval for k, v in sensory_results[s].items() if v]
            adl_str = "、".join(preview_adl_items) if preview_adl_items else "特記なし"
            observation_str = "、".join(preview_observation_items) if preview_observation_items else "特記なし"
            if adl_notes: adl_str += f" / 特記：{adl_notes}"

            # 腱反射（頸部・腰部）。検査した反射だけを送る
            reflex_prompt_line = (
                f"\n・腱反射（括弧内は主な髄節レベルの目安）：{'、'.join(reflex_prompt_items)}"
                if reflex_prompt_items
                else ""
            )
            flexibility_str = ""
            if joint == "腰部":
                flex_items = []
                if ffd_val is not None: flex_items.append(f"FFD({ffd_val}cm)")
                if thomas_r: flex_items.append("Thomasテスト(右陽性)")
                if thomas_l: flex_items.append("Thomasテスト(左陽性)")
                if ely_r: flex_items.append("Elyテスト(右陽性)")
                if ely_l: flex_items.append("Elyテスト(左陽性)")
                if k_ext_r: flex_items.append("90-90膝伸展テスト(右陽性)")
                if k_ext_l: flex_items.append("90-90膝伸展テスト(左陽性)")
                if slr_ang_r is not None: flex_items.append(f"SLR(右{slr_ang_r}°)")
                if slr_ang_l is not None: flex_items.append(f"SLR(左{slr_ang_l}°)")
                flexibility_str = "、".join(flex_items) if flex_items else "特記なし"

            # 左右比較の記号を使った場合だけ、記号の意味と書き方を添える
            mmt_comparison_note = (
                "\n　※「右4＞左4」は同じグレードでも右の筋力が左より強いことを示す。"
                "記号がある筋は「右MMT4、左MMT4（右＞左）」のように記号の意味を保って記載すること。"
                if mmt_comparison_used
                else ""
            )
            common_data = f"""
【データ】
・病名：{diagnosis} / 部位：{joint}
・職業：{occupation.strip() if occupation.strip() else "未入力"}
・問診（患者本人から聴取した内容）：{interview_notes.strip() if interview_notes.strip() else "入力なし"}
・医師より：{doctor_notes.strip() if doctor_notes.strip() else "入力なし"}
・MRI所見（医師の読影・説明。PTが新たに解釈・追加しないこと）：{mri_findings.strip() if mri_findings.strip() else "入力なし"}
・その他の部門より：{other_dept_info.strip() if other_dept_info.strip() else "特記なし"}
・疼痛：{pain_str}
・ROM（参考値から5°以上の差、疼痛、End-Feel、左右差のいずれかがある測定値）：{"、".join(rom_list) if rom_list else "特記なし"}{motion_prompt_line}
"""
            if joint == "腰部":
                common_data += f"・筋柔軟性テスト：{flexibility_str}\n"

            common_data += (
                f"・関節弛緩性テスト：{laxity_prompt_result} / "
                f"合計{laxity_score:.1f}点（{LAXITY_MAX_SCORE:.1f}点満点）\n"
            )
            if grip_strength_items:
                common_data += f"・握力：{'、'.join(grip_strength_items)}\n"
            if balance_evaluation_enabled:
                common_data += "・バランス評価：\n"
                if balance_prompt_lines:
                    common_data += "\n".join(
                        f"　{balance_line}" for balance_line in balance_prompt_lines
                    )
                    common_data += "\n"
                else:
                    common_data += "　未測定\n"

            common_data += f"""・MMT（測定値）：{"、".join(mmt_list) if mmt_list else "特記なし"}{mmt_comparison_note}
・感覚異常：{"、".join(sensory_pos) if sensory_pos else "特記なし"}{reflex_prompt_line}
・陽性テスト：{"、".join(special_pos) if special_pos else "特記なし"}
・動作/制限(ADL)：{adl_str}
・観察所見（姿勢・変形・歩行など。ADLではない）：{observation_str}
"""
            if normalized_pt_observation:
                common_data += (
                    "・PT自由記載（［補足評価］はPTの追加評価・観察所見、［PT推論］はPTの臨床推論）："
                    f"{normalized_pt_observation}\n"
                )
            else:
                common_data += "・PT自由記載：入力なし\n"

            balance_interpretation_instruction = ""
            balance_initial_output_instruction = ""
            balance_reevaluation_instruction = ""
            if balance_evaluation_enabled:
                balance_interpretation_instruction = """
【バランス評価の解釈】
・測定されているTUG、片脚立位時間、SEBTをバランス機能として評価し、左右差を考慮してください。
・TUGは歩行補助具・介助条件も考慮してください。
・参考カットオフを絶対的な診断基準として扱わず、年齢、疾患、術後時期、疼痛、ROM、筋力、歩行、ADLと統合して解釈してください。
・カットオフだけで転倒リスクや傷害リスクを断定しないでください。
・未測定項目を異常と判断せず、入力されていない測定値を推測しないでください。
"""
                balance_initial_output_instruction = "・バランス評価の測定値が1つ以上ある場合は、「バランス評価：」を単独行で表示し、測定された項目だけを次行以降へ全角スペース1つで字下げして記載してください。TUG、片脚立位時間、SEBT Composite score、前方到達左右差を入力どおりに記載し、参考値は断定せず統合的な所見としてください。すべて未測定の場合は「異常なし」と推測して出力せず、バランス評価項目自体を省略してください。"
                balance_reevaluation_instruction = "・バランス評価の測定値がある場合は、優先的問題点、目標、治療方針の判断材料へ含めてください。ただし、【実施プログラム】には計画書更新用カルテ内容に記載されていないプログラムを追加しないでください。"
        
            # PTが目標を入力した場合は、その内容を計画書の目標の土台にする
            goal_lines = []
            if short_term_goal.strip():
                goal_lines.append(f"・PTが設定した短期目標：{short_term_goal.strip()}")
            if long_term_goal.strip():
                goal_lines.append(f"・PTが設定した長期目標：{long_term_goal.strip()}")
            if goal_lines:
                pt_goal_block = "\n".join(goal_lines) + """
【PTが設定した目標の扱い】
・PTが設定した目標がある場合、計画書の【短期目標】【長期目標】はその内容をもとに作成し、目標の内容・期間・数値・動作を変えないでください。指定の文字数に収まるよう表現だけを整えてください。
・PTが設定した目標は、治療方針、参加制限・機能障害に対する具体的な対応方針とも矛盾しないように反映してください。
・PTが設定していない側の目標（短期または長期）は、従来どおり評価結果から作成してください。
"""
            else:
                pt_goal_block = ""
            # 職業がある場合だけ、目標・方針へ反映するよう指示する（未入力なら推測させない）
            if occupation.strip():
                occupation_instruction = """
【職業の反映】
・入力された職業から想定される仕事上の動作・姿勢・負荷（例：長時間座位、重量物の運搬、立ち仕事）を考慮し、短期目標、長期目標、治療方針、参加制限に対する具体的な対応方針へ反映してください。
・電子カルテ用の出力がある場合は、理学療法評価の中で職業上の動作と評価結果の関連に触れてください。
・職業から一般的に想定される内容は「〜が想定される」など非断定的に記載し、入力されていない勤務時間、職場環境、復職時期などを事実として追加しないでください。
"""
            else:
                occupation_instruction = "・職業は未入力です。職業や仕事内容を推測して記載しないでください。"

            if patient_change:
                prompt = f"""
あなたは19年の経験を持つベテラン理学療法士です。以下の評価データと【計画書更新用カルテ内容】をもとに、指定された【条件】を厳格に守って文章を作成してください。
{common_data}
【計画書更新用カルテ内容】
{patient_change}
【条件】
{balance_interpretation_instruction}
{balance_reevaluation_instruction}
{occupation_instruction}
{pt_goal_block}
{build_output_quality_instruction(is_reevaluation=True)}
{build_pt_free_text_instruction(is_reevaluation=True)}
今回は「計画書の更新」です。以下の【11項目】のみを出力してください。挨拶や前置きは不要です。文章中での強調記号（カッコやアスタリスク等）は一切使用しないでください（指定した項目名のみ【】を使用可）。
・【疼痛について】（20文字以内。変化の経過を踏まえて記載）
・【筋力について】（20文字以内。変化の経過を踏まえて記載）
・【感覚異常について】（20文字以内。変化の経過を踏まえて記載）
・【可動域について】（20文字以内。変化の経過を踏まえ、疼痛を伴う制限がある場合はその旨を記載）
・【優先的問題点】
  現在の評価結果と計画書更新用カルテ内容を統合し、疼痛、機能障害、ADL・参加制限、治療上の課題を総合して、優先順位の高い順に必ず次の形式で3項目を記載してください。
  ＃1 〇〇
  ＃2 〇〇
  ＃3 〇〇
  同じ問題の言い換えによる重複を避け、各項目は計画書へ転記しやすい簡潔な表現にしてください。入力情報から判断できない内容や新しい診断名を推測で追加しないでください。3項目を抽出できる情報がない場合も番号は省略せず、「情報不足：判断できる記載なし」など不足が分かる表現にしてください。
・【短期目標】（100文字以内。変化の経過を踏まえて記載）
・【長期目標】（50文字以内。変化の経過を踏まえて記載）
・【治療方針】（120文字以内。変化の経過とPT自由記載に明示された推論を踏まえて記載）
・【実施プログラム】
  計画書更新用カルテ内容に実際に記載されている実施内容だけを、身体部位とプログラムの種類ごとに整理して箇条書きにしてください。出力は原則5行、最大5行とし、情報が少ない場合は無理に5行へ水増ししないでください。
  個別の運動名や治療手技を細かく羅列せず、同じ身体部位・同じ目的の内容は1行へ統合し、基本的に「部位＋プログラムの種類」で表現してください。個別種目名は分類に必要な場合だけ使用してください。
  分類例は「頸肩部・肩甲帯のストレッチ」「胸郭・体幹部のストレッチ」「腰部・骨盤周囲のストレッチ」「股関節周囲筋の筋力エクササイズ」「膝関節周囲筋の筋力エクササイズ」「足関節・足部の可動域練習」「上肢・手指の機能練習」「立ち上がり・歩行・階段などの動作練習」「バランス練習」「自主トレーニング・生活指導」です。これは分類の参考であり、カルテに記載のない項目を追加してはいけません。
  5種類を超える場合は近い内容を統合し、複数回実施、現在の主症状や優先的問題点との関連、継続実施、動作・ADL改善との関連、自主トレーニングとしての指導の順に優先度を判断して5行以内にしてください。
  各行は「・〇〇」の形式とし、目的や効果の説明、継続・変更・追加などの方針、回数・セット数、詳細な負荷量は出力しないでください。カルテにない部位、運動、治療内容を提案・推測せず、曖昧で分類できない記載は採用しないでください。該当項目がない場合は「・カルテ記載から確認できる実施プログラムなし」とだけ記載してください。
  例：ハムストリングス・腓腹筋・股関節外旋の各ストレッチは「・股関節・下肢筋群のストレッチ」、ブリッジ・クラムシェル・ヒップアブダクションは「・殿筋群・体幹筋群の筋力エクササイズ」のように統合してください。
・【参加制限に対する具体的な対応方針】（200文字以内、簡潔な「です・ます調」。適宜改行を入れること。ただし、空行（空白の行）は絶対に作らず、行を詰めて出力すること）
・【機能障害に対する具体的な対応方針】（200文字以内、簡潔な「です・ます調」。適宜改行を入れること。ただし、空行（空白の行）は絶対に作らず、行を詰めて出力すること）
"""
            else:
                prompt = f"""
あなたは19年の経験を持つベテラン理学療法士です。以下のデータを元に電子カルテと計画書を作成してください。
{common_data}
【条件】
{balance_interpretation_instruction}
{occupation_instruction}
{pt_goal_block}
{build_output_quality_instruction(is_reevaluation=False)}
{build_pt_free_text_instruction(is_reevaluation=False)}
以下の構成と文字数制限を必ず遵守して出力してください。挨拶や前置きは不要です。いきなり【電子カルテ用】から出力してください。文章中での強調記号（カッコやアスタリスク等）は一切使用しないでください（指定した項目名のみ【】を使用可）。ただし、電子カルテ用の筋力項目では、筋名に付記した髄節レベルの括弧表記（例：棘上筋（C5-C6））をそのまま使用してください。
【電子カルテ用】
{balance_initial_output_instruction}
・実施した評価結果は、各評価項目の「項目名：」だけを1行で表示し、結果は必ず次の行へ表示してください。「項目名：結果」の1行形式にはしないでください。
・結果行の先頭には、半角スペースではなく全角スペース「　」を1つ入れてください。項目名と結果の間、および次の項目との間に空行を入れないでください。
・結果が複数行になる場合も、各結果行の先頭へ全角スペース「　」を1つ入れてください。箇条書きにする場合は「　・結果」の形式にしてください。
・疼痛、関節可動域、関節弛緩性テスト、筋力、握力、感覚、スペシャルテスト、理学療法評価、ADL、および出力するその他の評価項目を同じ形式に統一してください。測定対象外などで項目を出力しない場合を除き、項目名だけを出力して結果を空欄にしないでください。
・筋力は筋名とMMTの値のみを記載し、髄節レベル（神経根・神経支配）は記載しないでください。
・腱反射のデータがある場合は、感覚の次に「腱反射：」の項目を設け、反射名と左右のグレードを入力どおりに記載してください（髄節レベルの括弧は書かない）。腱反射の結果だけで障害髄節を断定しないでください。
・次のレイアウト例に従ってください。例の筋名・数値・左右はすべて架空であり、評価結果として流用してはいけません。与えられたデータを変更・要約せずに記載し、入力データに片側の値しかない項目は、その側だけを記載してください。入力されていない反対側の値や項目を推測で補ってはいけません。
  疼痛：
  　安静時0、夜間時0、動作時0
  関節可動域：
  　［ROM表］
  筋力：
  　［MMT表］
・ROMとMMTの測定値は、アプリが入力値から表を作って「［ROM表］」「［MMT表］」の目印と置き換えます。関節可動域・筋力の見出しの次の行には目印だけを書き、測定値を文章や「、」区切りで書き並べないでください。疼痛を伴う制限や左右差など、測定値以外の補足がある場合だけ、目印の次の行に全角スペースで字下げして簡潔に書いてください。入力データにROMまたはMMTの測定値がない場合は、その目印と見出しは書かないでください。
・優先順位が高い問題点を「優先的問題点：」の単独行に続けて、各結果行を全角スペースで字下げし、必ず「　＃1 〇〇」「　＃2 〇〇」「　＃3 〇〇」の3行で記載してください（改善が見込める、かつ構造化評価とPT自由記載に明示された推論から導き出される視点から判断。1項目につき30文字程度で簡潔に）。
・最後に必ず以下の期限をそのまま記載してください：
  【標準算定期限】：{std_deadline_str}
  【リハビリ期限】：{rehab_deadline_str}
【計画書用】
・ここから始まる計画書部分は、上記のカルテ用レイアウト指示の対象外です。以下に指定した従来の見出し・形式を変更しないでください。
・【疼痛について】（20文字以内）
・【筋力について】（20文字以内）
・【感覚異常について】（20文字以内）
・【可動域について】（20文字以内。疼痛を伴う制限がある場合はその旨を記載）
・【短期目標】（100文字以内）
・【長期目標】（50文字以内）
・【治療方針】（120文字以内）
・【治療内容】（必要な治療プログラムを「①」「②」のような番号付き箇条書きで列挙、最大6行）
・【参加制限に対する具体的な対応方針】（200文字以内、簡潔な「です・ます調」。適宜改行を入れること。ただし、空行（空白の行）は絶対に作らず、行を詰めて出力すること）
・【機能障害に対する具体的な対応方針】（200文字以内、簡潔な「です・ます調」。適宜改行を入れること。ただし、空行（空白の行）は絶対に作らず、行を詰めて出力すること）
"""
            try:
                with st.spinner("Geminiがカルテ・計画書を作成中です..."):
                    # google-genai（後継SDK）で呼び出す。旧SDK google-generativeai はサポート終了
                    # ※Clientは変数に保持すること（使い捨てにすると途中で閉じられて通信できなくなる）
                    gemini_client = genai.Client(api_key=gemini_key)
                    # このキーで使えるモデルを確認し、キーの種類に合った順で試す
                    # （一覧の取得は通信が発生するため、同じキーなら2回目以降は覚えておいた一覧を使う）
                    model_cache_key = "_available_models_" + hashlib.sha256(gemini_key.encode("utf-8")).hexdigest()[:16]
                    available_models = st.session_state.get(model_cache_key)
                    if not available_models:
                        available_models = list_generate_models(gemini_client)
                        st.session_state[model_cache_key] = available_models
                    if key_type == "paid":
                        candidate_models = order_paid_candidate_models(available_models, first=manual_model or None)
                    else:
                        candidate_models = order_candidate_models(available_models, first=manual_model or None)
                    generation_started = time.monotonic()
                    response, used_model, model_failures = generate_with_fallback(
                        gemini_client, candidate_models, prompt
                    )
                    generation_seconds = time.monotonic() - generation_started
            except Exception as error:
                message_level, safe_message = classify_gemini_error(error)
                if message_level == "warning":
                    st.warning(safe_message)
                else:
                    st.error(safe_message)
                # 原因を特定できるよう、モデルごとの失敗内容を表示（APIキーは伏せ字）
                failure_lines = [
                    f"- {model}：{detail}" for model, detail in getattr(error, "model_failures", [])
                ] or [f"- {summarize_gemini_error_detail(error)}"]
                with st.expander("エラーの詳細（管理者向け）"):
                    st.markdown("\n".join(failure_lines))
                return

            try:
                response_text = response.text
            except Exception:
                response_text = None

            if not response_text or not response_text.strip():
                if response_may_be_blocked_by_safety(response):
                    st.warning(
                        "Geminiの安全性フィルタなどにより、レスポンス本文が返されなかった可能性があります。"
                        "個人情報や不適切な表現が含まれていないか、入力内容を確認してください。"
                    )
                else:
                    st.error(
                        "Geminiのレスポンス本文を取得できませんでした。"
                        "モデル名、利用上限、安全性フィルタ、通信状況を確認してください。"
                    )
                return

            # 電子カルテ用（初回評価）では、目印をROM・MMTの表に置き換える
            if not patient_change:
                response_text = insert_measurement_table(
                    response_text, "関節可動域：", ROM_TABLE_MARKER, rom_table_lines
                )
                response_text = insert_measurement_table(
                    response_text, "筋力：", MMT_TABLE_MARKER, mmt_table_lines
                )

            missing_items, output_too_short, output_too_long = validate_ai_output(
                response_text,
                is_reevaluation=bool(patient_change),
                require_balance=balance_measured and not bool(patient_change),
                has_pt_free_text=bool(normalized_pt_observation),
            )

            # 「（100文字以内）」などの指示文が出力に残っていないか確認する
            instruction_leftovers = find_instruction_leftovers(response_text)
            if instruction_leftovers:
                missing_items = list(missing_items) + [
                    f"指示文の残り（{'、'.join(instruction_leftovers[:3])}）"
                ]

            display_text = response_text
            translation_warning = None
            if target_translation_language is not None:
                plan_text = extract_rehabilitation_plan_section(response_text)
                if plan_text is None:
                    translation_warning = (
                        "計画書部分を抽出できなかったため、翻訳を追加できませんでした。"
                        "日本語原文をご確認ください。"
                    )
                else:
                    translation_prompt = build_plan_translation_prompt(
                        plan_text,
                        target_translation_language,
                    )
                    try:
                        with st.spinner(f"計画書を{translation_language_label}へ翻訳中です..."):
                            translation_response, _, _ = generate_with_fallback(
                                gemini_client, [used_model], translation_prompt
                            )
                    except Exception as error:
                        _, safe_message = classify_gemini_error(error)
                        translation_warning = (
                            "計画書の翻訳に失敗しました。日本語原文をご確認ください。\n\n"
                            f"{safe_message}"
                        )
                    else:
                        try:
                            translated_plan_text = translation_response.text
                        except Exception:
                            translated_plan_text = None

                        if not translated_plan_text or not translated_plan_text.strip():
                            if response_may_be_blocked_by_safety(translation_response):
                                translation_warning = (
                                    "安全性フィルタなどにより翻訳結果を取得できませんでした。"
                                    "日本語原文をご確認ください。"
                                )
                            else:
                                translation_warning = (
                                    "翻訳結果を取得できませんでした。日本語原文をご確認ください。"
                                )
                        elif not is_plan_translation_usable(plan_text, translated_plan_text):
                            translation_warning = (
                                "翻訳結果が日本語原文と同一、または短すぎる可能性があるため、"
                                "翻訳を追加しませんでした。日本語原文をご確認ください。"
                            )
                        else:
                            display_text = (
                                f"{response_text}\n\n"
                                f"【計画書翻訳：{translation_language_label}】\n"
                                f"{translated_plan_text.strip()}\n\n"
                                "※AIによる参考翻訳です。使用前に医療スタッフが日本語原文と照合してください。"
                            )

            # プロトコール：キーワードがある場合だけ、検索グラウンディングつきで別に問い合わせる
            protocol_warning = None
            protocol_model = None
            if protocol_keyword.strip():
                try:
                    with st.spinner(f"「{protocol_keyword.strip()}」のプロトコールを検索中です..."):
                        # 検索つきで使えるモデルを順に試す（無料枠で検索できるモデルが先頭）
                        protocol_response, protocol_search_model, _ = generate_with_fallback(
                            gemini_client,
                            order_candidate_models(available_models, preferred=PREFERRED_SEARCH_MODELS),
                            build_protocol_prompt(protocol_keyword, protocol_base_date),
                            config=genai_types.GenerateContentConfig(
                                tools=[genai_types.Tool(google_search=genai_types.GoogleSearch())]
                            ),
                        )
                    protocol_text = getattr(protocol_response, "text", None)
                except Exception as error:
                    _, safe_message = classify_gemini_error(error)
                    protocol_text = None
                    protocol_warning = f"プロトコールの検索に失敗したため、追記しませんでした。\n\n{safe_message}"
                if protocol_text and protocol_text.strip():
                    protocol_model = protocol_search_model
                    display_text = (
                        f"{display_text}\n\n"
                        + build_protocol_section(
                            protocol_keyword,
                            protocol_base_date,
                            protocol_text,
                            extract_grounding_sources(protocol_response),
                            start_date=protocol_day_zero,
                            start_label=protocol_day_zero_label,
                        )
                    )
                elif protocol_warning is None:
                    protocol_warning = "プロトコールの検索結果を取得できなかったため、追記しませんでした。"

            generated_at = datetime.datetime.now(JAPAN_TIMEZONE)
            is_reevaluation_output = bool(patient_change)
            # 画面操作による再実行で結果が消えないよう、session_stateへ保持する
            st.session_state[GENERATION_RESULT_STATE_KEY] = {
                "download_text": build_output_download_text(
                    display_text,
                    joint=joint,
                    is_reevaluation=is_reevaluation_output,
                    generated_at=generated_at,
                    used_models=format_used_models(used_model, protocol_model),
                ),
                "file_name": build_output_file_name(
                    joint,
                    is_reevaluation_output,
                    generated_at,
                ),
                "display_text": display_text,
                "missing_items": list(missing_items),
                "output_too_short": output_too_short,
                "output_too_long": output_too_long,
                "output_length": len(response_text.strip()),
                "translation_warning": translation_warning,
                "protocol_warning": protocol_warning,
                "used_model": used_model,
                "protocol_model": protocol_model,
                "model_failures": model_failures,
                "generation_seconds": generation_seconds,
            }
            # 自動保存は生成した直後の1回だけ行う
            st.session_state[PENDING_AUTO_DOWNLOAD_STATE_KEY] = True

    generation_result = st.session_state.get(GENERATION_RESULT_STATE_KEY)
    if generation_result:
        st.subheader("✨ 出力結果")
        st.warning(
            "AI生成文は下書きです。必ず医療者が内容を確認・修正してから使用してください。\n\n"
            "診断や治療方針の最終判断は、医師・担当医療者が行ってください。"
        )
        st.caption(
            "直前に生成した結果を表示しています。入力内容を変更した場合は、"
            "もう一度「生成開始」を押してください。"
        )
        if generation_result.get("used_model"):
            switched_note = "（使えなかったモデルを飛ばして自動で切り替えました）" if generation_result.get("model_failures") else ""
            seconds_note = (
                f"／作成時間：約{generation_result['generation_seconds']:.0f}秒"
                if generation_result.get("generation_seconds") is not None
                else ""
            )
            used_models_text = format_used_models(
                generation_result["used_model"], generation_result.get("protocol_model")
            )
            st.info(f"🤖 使用したAIモデル｜{used_models_text}{seconds_note}{switched_note}")
            if generation_result.get("model_failures"):
                with st.expander("飛ばしたモデルの詳細（管理者向け）"):
                    st.markdown("\n".join(f"- {model}：{detail}" for model, detail in generation_result["model_failures"]))
        if generation_result["missing_items"]:
            st.warning(
                "AI出力に不足または形式上の確認が必要な項目があります。"
                "医療者が内容を確認してください。\n\n"
                f"確認候補: {', '.join(generation_result['missing_items'])}"
            )
        if generation_result["output_too_short"]:
            st.warning(f"出力が短すぎる可能性があります。（{generation_result['output_length']}文字）")
        if generation_result["output_too_long"]:
            st.warning(f"出力が長すぎる可能性があります。（{generation_result['output_length']}文字）")
        st.text_area("Copy & Paste", generation_result["display_text"], height=600, key=f"copy_paste_{panel}_{generation_result['file_name']}")
        if generation_result["translation_warning"]:
            st.warning(generation_result["translation_warning"])
        if generation_result.get("protocol_warning"):
            st.warning(generation_result["protocol_warning"])

        st.download_button(
            "💾 テキストで保存",
            data=generation_result["download_text"].encode("utf-8-sig"),
            file_name=generation_result["file_name"],
            mime="text/plain",
            on_click="ignore",
            key=f"download_{panel}_{generation_result['file_name']}",
        )
        if st.session_state.pop(PENDING_AUTO_DOWNLOAD_STATE_KEY, False) and auto_download_enabled:
            render_auto_download(
                build_auto_download_html(
                    generation_result["download_text"],
                    generation_result["file_name"],
                )
            )
            st.caption(
                f"「{generation_result['file_name']}」の自動保存を実行しました。"
                "ダウンロードされていない場合は「テキストで保存」を押してください。"
            )


# ⑧と⑨の両方に同じ「確認・生成」を置く（⑨は計画書更新の入力があるときだけ）
with tab_consider:
    render_generation_panel("consider")
with tab_plan_update:
    render_generation_panel("plan")

# 初めて表示された入力欄の値を「初期値」として覚える（リセットで使う）。必ずファイルの最後に置く
remember_input_defaults()
