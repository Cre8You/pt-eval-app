import base64
import calendar
import datetime
import hashlib
import json
import math
import re
import time


ROM_REFERENCE_VALUES = {
    "頸部": {
        "屈曲": 60,
        "伸展": 50,
        "右側屈": 50,
        "左側屈": 50,
        "右回旋": 60,
        "左回旋": 60,
        "CV角": None,
        # 肩甲帯（左右で測定する）
        "肩甲帯屈曲": 20,
        "肩甲帯伸展": 20,
        "肩甲帯挙上": 20,
        "肩甲帯引き下げ": 10,
    },
    "腰部": {
        "屈曲": 45,
        "伸展": 30,
        "右側屈": 50,
        "左側屈": 50,
        "右回旋": 40,
        "左回旋": 40,
        "股関節屈曲": 125,
        "股関節伸展": 15,
        "股関節外転": 45,
        "股関節内転": 20,
        "股関節外旋": 45,
        "股関節内旋": 45,
        "膝関節屈曲": 130,
        "膝関節伸展": 0,
        "足関節背屈": 20,
        "足関節底屈": 45,
    },
    "肩関節": {
        "屈曲": 180,
        "伸展": 50,
        "外転": 180,
        "内転": 0,
        "外旋(1st)": 60,
        "外旋(2nd)": 90,
        "外旋(3rd)": None,
        "内旋(結帯)": None,
    },
    "肘関節": {
        "屈曲": 145,
        "伸展": 5,
        "回外": 90,
        "回内": 90,
        "外反": None,
    },
    "手関節": {
        "掌屈": 90,
        "背屈": 70,
        "橈屈": 25,
        "尺屈": 55,
        "母指橈側外転": 60,
        "母指掌側外転": 90,
        "母指対立": None,
    },
    "手指": {
        "MP屈曲": 90,
        "MP伸展": 45,
        "PIP屈曲": 100,
        "PIP伸展": 0,
        "DIP屈曲": 80,
        "DIP伸展": 0,
    },
    "股関節": {
        "屈曲": 125,
        "伸展": 15,
        "外転": 45,
        "内転": 20,
        "外旋": 45,
        "内旋": 45,
        "膝関節屈曲": 130,
        "膝関節伸展": 0,
        "足関節背屈": 20,
        "足関節底屈": 45,
        "SLR": None,
    },
    "膝関節": {
        "股関節屈曲": 125,
        "股関節伸展": 15,
        "股関節外転": 45,
        "股関節内転": 20,
        "股関節外旋": 45,
        "股関節内旋": 45,
        "屈曲": 130,
        "伸展": 0,
        "足関節背屈": 20,
        "足関節底屈": 45,
        "SLR": None,
    },
    "足関節": {
        "背屈": 20,
        "底屈": 45,
        "膝関節屈曲": 130,
        "膝関節伸展": 0,
        "SLR": None,
    },
}

# 関節可動域表示ならびに測定法（2022年4月改訂）の基本軸・移動軸。
# 参考可動域がない項目（CV角、外旋(3rd)、内旋(結帯)、外反、母指対立、SLR）は対象外。
_CERVICAL_FLEXION_AXES = ("肩峰を通る床への垂直線", "外耳孔と頭頂を結ぶ線")
# 肩甲帯（日本リハビリテーション医学会ほか『関節可動域表示ならびに測定法（2022年4月改訂）』）
_SCAPULAR_FLEXION_AXES = ("両側の肩峰を結ぶ線", "頭頂と肩峰を結ぶ線")
_SCAPULAR_ELEVATION_AXES = ("両側の肩峰を結ぶ線", "肩峰と胸骨上縁を結ぶ線")
_CERVICAL_LATERAL_FLEXION_AXES = (
    "第7頸椎棘突起と第1仙椎の棘突起を結ぶ線",
    "頭頂と第7頸椎棘突起を結ぶ線",
)
_CERVICAL_ROTATION_AXES = ("両側の肩峰を結ぶ線への垂直線", "鼻梁と後頭結節を結ぶ線")
_THORACOLUMBAR_FLEXION_AXES = ("仙骨後面", "第1胸椎棘突起と第5腰椎棘突起を結ぶ線")
_THORACOLUMBAR_LATERAL_FLEXION_AXES = (
    "ヤコビー線の中点に立てた垂直線",
    "第1胸椎棘突起と第5腰椎棘突起を結ぶ線",
)
_THORACOLUMBAR_ROTATION_AXES = ("両側の後上腸骨棘を結ぶ線", "両側の肩峰を結ぶ線")
_SHOULDER_ELEVATION_AXES = ("肩峰を通る床への垂直線", "上腕骨")
_SHOULDER_ROTATION_AXES = ("肘を通る前額面への垂直線", "尺骨")
_ELBOW_AXES = ("上腕骨", "橈骨")
_FOREARM_AXES = ("床への垂直線", "手指を伸展した手掌面")
_WRIST_FLEXION_AXES = ("橈骨", "第2中手骨")
_WRIST_DEVIATION_AXES = ("前腕の中央線", "第3中手骨")
_THUMB_ABDUCTION_AXES = ("示指（橈骨の延長上）", "母指")
_MP_AXES = ("第2-5中手骨", "第2-5基節骨")
_PIP_AXES = ("第2-5基節骨", "第2-5中節骨")
_DIP_AXES = ("第2-5中節骨", "第2-5末節骨")
_HIP_FLEXION_AXES = ("体幹と平行な線", "大腿骨（大転子と大腿骨外顆の中心を結ぶ線）")
_HIP_ABDUCTION_AXES = (
    "両側の上前腸骨棘を結ぶ線への垂直線",
    "大腿中央線（上前腸骨棘より膝蓋骨中心を結ぶ線）",
)
_HIP_ROTATION_AXES = (
    "膝蓋骨より下ろした垂直線",
    "下腿中央線（膝蓋骨中心より足関節内外果中央を結ぶ線）",
)
_KNEE_AXES = ("大腿骨", "腓骨（腓骨頭と外果を結ぶ線）")
_ANKLE_AXES = ("矢状面における腓骨長軸への垂直線", "足底面")

_HIP_AXES_BY_MOTION = {
    "屈曲": _HIP_FLEXION_AXES,
    "伸展": _HIP_FLEXION_AXES,
    "外転": _HIP_ABDUCTION_AXES,
    "内転": _HIP_ABDUCTION_AXES,
    "外旋": _HIP_ROTATION_AXES,
    "内旋": _HIP_ROTATION_AXES,
}
_LOWER_LIMB_ADDITIONAL_AXES = {
    "膝関節屈曲": _KNEE_AXES,
    "膝関節伸展": _KNEE_AXES,
    "足関節背屈": _ANKLE_AXES,
    "足関節底屈": _ANKLE_AXES,
}
_PREFIXED_HIP_AXES = {
    f"股関節{motion}": axes for motion, axes in _HIP_AXES_BY_MOTION.items()
}

ROM_MEASUREMENT_AXES = {
    "頸部": {
        "屈曲": _CERVICAL_FLEXION_AXES,
        "伸展": _CERVICAL_FLEXION_AXES,
        "右側屈": _CERVICAL_LATERAL_FLEXION_AXES,
        "左側屈": _CERVICAL_LATERAL_FLEXION_AXES,
        "右回旋": _CERVICAL_ROTATION_AXES,
        "左回旋": _CERVICAL_ROTATION_AXES,
        "肩甲帯屈曲": _SCAPULAR_FLEXION_AXES,
        "肩甲帯伸展": _SCAPULAR_FLEXION_AXES,
        "肩甲帯挙上": _SCAPULAR_ELEVATION_AXES,
        "肩甲帯引き下げ": _SCAPULAR_ELEVATION_AXES,
    },
    "腰部": {
        "屈曲": _THORACOLUMBAR_FLEXION_AXES,
        "伸展": _THORACOLUMBAR_FLEXION_AXES,
        "右側屈": _THORACOLUMBAR_LATERAL_FLEXION_AXES,
        "左側屈": _THORACOLUMBAR_LATERAL_FLEXION_AXES,
        "右回旋": _THORACOLUMBAR_ROTATION_AXES,
        "左回旋": _THORACOLUMBAR_ROTATION_AXES,
        **_PREFIXED_HIP_AXES,
        **_LOWER_LIMB_ADDITIONAL_AXES,
    },
    "肩関節": {
        "屈曲": _SHOULDER_ELEVATION_AXES,
        "伸展": _SHOULDER_ELEVATION_AXES,
        "外転": _SHOULDER_ELEVATION_AXES,
        "内転": _SHOULDER_ELEVATION_AXES,
        "外旋(1st)": _SHOULDER_ROTATION_AXES,
        "外旋(2nd)": _SHOULDER_ROTATION_AXES,
    },
    "肘関節": {
        "屈曲": _ELBOW_AXES,
        "伸展": _ELBOW_AXES,
        "回外": _FOREARM_AXES,
        "回内": _FOREARM_AXES,
    },
    "手関節": {
        "掌屈": _WRIST_FLEXION_AXES,
        "背屈": _WRIST_FLEXION_AXES,
        "橈屈": _WRIST_DEVIATION_AXES,
        "尺屈": _WRIST_DEVIATION_AXES,
        "母指橈側外転": _THUMB_ABDUCTION_AXES,
        "母指掌側外転": _THUMB_ABDUCTION_AXES,
    },
    "手指": {
        "MP屈曲": _MP_AXES,
        "MP伸展": _MP_AXES,
        "PIP屈曲": _PIP_AXES,
        "PIP伸展": _PIP_AXES,
        "DIP屈曲": _DIP_AXES,
        "DIP伸展": _DIP_AXES,
    },
    "股関節": {**_HIP_AXES_BY_MOTION, **_LOWER_LIMB_ADDITIONAL_AXES},
    "膝関節": {
        **_PREFIXED_HIP_AXES,
        "屈曲": _KNEE_AXES,
        "伸展": _KNEE_AXES,
        "足関節背屈": _ANKLE_AXES,
        "足関節底屈": _ANKLE_AXES,
    },
    "足関節": {
        "背屈": _ANKLE_AXES,
        "底屈": _ANKLE_AXES,
        "膝関節屈曲": _KNEE_AXES,
        "膝関節伸展": _KNEE_AXES,
    },
}

MMT_MYOTOME_MAP = {
    "頚部伸筋群": "C2-C4",
    "僧帽筋上部": "C3-C4・副神経",
    "肩甲挙筋": "C3-C5",
    "前鋸筋": "C5-C7",
    "上腕二頭筋": "C5-C6、主にC5",
    "上腕三頭筋": "C6-C8、主にC7",
    "肩甲下筋": "C5-C6",
    "上腕筋": "C5-C6",
    "腕橈骨筋": "C5-C6、主にC6",
    "棘上筋": "C5-C6",
    "棘下筋": "C5-C6",
    "小円筋": "C5-C6",
    "三角筋(前・中・後)": "C5-C6",
    "僧帽筋(上・中・下)": "C3-C4・副神経",
    "円回内筋": "C6-C7",
    "方形回内筋": "C8-Th1",
    "回外筋": "C6-C7",
    "手関節伸筋": "C6-C8、主にC6",
    "手関節屈筋": "C6-Th1、主にC7",
    "骨間筋": "C8-Th1、主にTh1",
    "虫様筋": "C8-Th1",
    "体幹屈筋群": "Th7-L1",
    "体幹伸筋群": "Th1-L5、分節性",
    "腹斜筋群": "Th7-L1",
    "腸腰筋": "L1-L3、主にL2",
    "大殿筋": "L5-S2",
    "中殿筋": "L4-S1",
    "大腿筋膜張筋": "L4-S1",
    "ハムストリングス": "L5-S2",
    "大腿四頭筋": "L2-L4、主にL3",
    "前脛骨筋": "L4-L5、主にL4",
    "長腓骨筋": "L5-S1",
    "短腓骨筋": "L5-S1",
    "第三腓骨筋": "L5-S1",
    "下腿三頭筋": "S1-S2、主にS1",
    "足趾屈筋": "L5-S2",
    "足趾伸筋": "L5-S1、主にL5",
    "長母趾伸筋": "L4-S1、主にL5",
}

# 腰部の「髄節レベルのキーマッスル」（ASIA/ISNCSCIの下肢キーマッスルに準じる）
# 入力画面で髄節レベルの見出しとして使う。出力（カルテ）には髄節を書かない方針は変えない
LUMBAR_KEY_MUSCLES = {
    "腸腰筋": "L2",
    "大腿四頭筋": "L3",
    "前脛骨筋": "L4",
    "長母趾伸筋": "L5",
    "下腿三頭筋": "S1",
}

# 髄節レベルごとの代表的な腱反射とキーマッスル（⑤感覚・テストの髄節レベル表で使う）
# 腱反射は複数の神経根が関わるため、レベルは主な目安。
# 内側ハムストリングス反射（L5）は健常者でも出にくいことがあり、左右差の参考として扱う
SEGMENT_REFLEXES = {
    "頸部": {"C5": "上腕二頭筋反射", "C6": "腕橈骨筋反射", "C7": "上腕三頭筋反射"},
    "腰部": {"L4": "膝蓋腱反射", "L5": "内側ハムストリングス反射", "S1": "アキレス腱反射"},
}
SEGMENT_KEY_MUSCLES = {
    "C5": "肘屈筋（上腕二頭筋）",
    "C6": "手関節背屈筋",
    "C7": "肘伸筋（上腕三頭筋）",
    "C8": "指屈筋（中指）",
    "Th1": "小指外転筋",
    "L2": "腸腰筋",
    "L3": "大腿四頭筋",
    "L4": "前脛骨筋",
    "L5": "長母趾伸筋",
    "S1": "下腿三頭筋",
}
# 腱反射の記録（日本でよく使う －、±、＋、＋＋、＋＋＋ の表記）
REFLEX_GRADE_OPTIONS = ("消失(－)", "低下(±)", "正常(＋)", "やや亢進(＋＋)", "亢進(＋＋＋)")

NECK_MMT_ITEMS = (
    "頚部伸筋群",
    "僧帽筋上部",
    "肩甲挙筋",
    "前鋸筋",
    "上腕二頭筋",
    "上腕三頭筋",
    "上腕筋",
    "腕橈骨筋",
    "手関節伸筋",
    "手関節屈筋",
)


PRIVACY_PATTERNS = {
    "電話番号": re.compile(
        r"(?<!\d)(?:\+81|0)[-\s]?\d{1,4}[-ー‐−\s]?\d{1,4}[-ー‐−\s]?\d{3,4}(?!\d)"
    ),
    "メールアドレス": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "生年月日の可能性がある日付": re.compile(
        r"(?:生年月日|誕生日|DOB|birth(?:day)?|バースデー)\s*(?:は|[:：])?\s*"
        r"(?:(?:19|20)\d{2}[年/.\-]\s*\d{1,2}[月/.\-]\s*\d{1,2}日?"
        r"|(?:明治|大正|昭和|平成|令和)\s*\d{1,2}年\s*\d{1,2}月\s*\d{1,2}日)",
        re.IGNORECASE,
    ),
    "住所の可能性がある表記": re.compile(
        r"(?:(?:東京都|北海道|(?:大阪|京都)府|[一-鿿]{2,3}県).{0,30}(?:市|区|郡|町|村)|丁目|番地)"
    ),
    "個人名の可能性がある表記": re.compile(
        r"(?:氏名|患者名|名前|お名前)\s*[:：]?\s*[一-鿿々ぁ-んァ-ヶー・　]{2,20}"
    ),
}

INITIAL_OUTPUT_REQUIREMENTS = {
    "評価結果": ("電子カルテ用", "評価結果"),
    "問題点": ("問題点", "優先順位"),
    "短期目標": ("短期目標",),
    "長期目標": ("長期目標",),
    "治療方針": ("治療方針",),
    "治療内容": ("治療内容",),
}

REEVALUATION_OUTPUT_REQUIREMENTS = {
    "先月から今月の変化": ("疼痛について", "筋力について", "感覚異常について", "可動域について"),
    "現在の問題点": ("参加制限", "機能障害"),
    "今後の方針": ("治療方針", "対応方針"),
    "目標": ("短期目標", "長期目標"),
    "治療内容": ("治療内容", "治療方針", "対応方針"),
    "優先的問題点": ("優先的問題点", "優先順位の高い問題点", "主要問題点"),
    "実施プログラム": ("実施プログラム", "実施内容", "治療プログラム"),
}

PRIORITY_PROBLEM_HEADINGS = ("優先的問題点", "優先順位の高い問題点", "主要問題点")
PRIORITY_PROBLEM_ITEM_PATTERN = re.compile(
    r"^\s*(?:[＃#][1-9１-９]|[1-9１-９][\.．、\)]|[①②③④⑤⑥⑦⑧⑨]|・)\s*\S+",
    re.MULTILINE,
)
FULLWIDTH_PRIORITY_PROBLEM_ITEM_PATTERN = re.compile(
    r"^\s*＃([1-9１-９])\s*\S+",
    re.MULTILINE,
)
PROGRAM_HEADINGS = ("実施プログラム", "実施内容", "治療プログラム")
PROGRAM_ITEM_PATTERN = re.compile(
    r"^\s*(?:・|-|\*|[1-9１-９][\.．、\)]|[①②③④⑤⑥⑦⑧⑨])\s*\S+",
    re.MULTILINE,
)

PLAN_TRANSLATION_LANGUAGES = {
    "翻訳なし": None,
    "英語": "English",
    "中国語（簡体字）": "Simplified Chinese",
    "韓国語": "Korean",
    "ベトナム語": "Vietnamese",
    "ネパール語": "Nepali",
    "スペイン語": "Spanish",
}

REHABILITATION_PLAN_HEADINGS = (
    "リハビリテーション実施計画書案",
    "リハビリテーション計画書案",
    "リハビリ実施計画書案",
    "計画書案",
    "計画書用",
)
REHABILITATION_PLAN_CONTENT_HEADINGS = {
    "疼痛について",
    "筋力について",
    "感覚異常について",
    "可動域について",
    "優先的問題点",
    "優先順位の高い問題点",
    "主要問題点",
    "短期目標",
    "長期目標",
    "治療方針",
    "治療内容",
    "実施プログラム",
    "実施内容",
    "治療プログラム",
    "参加制限に対する具体的な対応方針",
    "機能障害に対する具体的な対応方針",
}
BRACKETED_HEADING_PATTERN = re.compile(r"^[ \t]*【\s*([^】\r\n]+?)\s*】", re.MULTILINE)
UNINDENTED_OUTPUT_HEADING_PATTERN = re.compile(
    r"^[ \t]*(?:【[^】\r\n]+】|[^\s　：:\r\n][^：:\r\n]*[：:])[ \t]*$",
    re.MULTILINE,
)
BULLET_LINE_PATTERN = re.compile(
    r"^(?:・\s*|[-*]\s+|[0-9０-９]+[.．、\)](?![0-9０-９])\s*|[①-⑳]\s*)\S"
)
DEPRECATED_REASONING_HEADINGS = ("補足評価結果", "PT推論", "臨床推論")

OUTPUT_MIN_LENGTH = 300
OUTPUT_MAX_LENGTH = 5000
PHYSICAL_THERAPY_EVALUATION_MIN_LENGTH = 150
PHYSICAL_THERAPY_EVALUATION_MAX_LENGTH = 250
LAXITY_MAX_SCORE = 7.0
LOWER_LIMB_BALANCE_JOINTS = {"股関節", "膝関節", "足関節"}
# バランス評価（TUG・片脚立位・SEBT）を入力できる部位（腰部も対象）
BALANCE_EVALUATION_JOINTS = LOWER_LIMB_BALANCE_JOINTS | {"腰部"}
TUG_REFERENCE_CUTOFF_SECONDS = 13.5
SINGLE_LEG_STANCE_REFERENCE_SECONDS = 5.0
SEBT_COMPOSITE_REFERENCE_PERCENT = 94.0
SEBT_ANTERIOR_ASYMMETRY_REFERENCE_CM = 4.0
ROM_REFERENCE_DIFFERENCE_THRESHOLD = 5
ROM_SIDE_DIFFERENCE_THRESHOLD = 5


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def should_include_rom_value(
    value,
    reference,
    *,
    has_pain=False,
    has_end_feel=False,
    contralateral_value=None,
):
    """Decide whether a measured ROM value is sent to the AI prompt.

    Values close to the reference are omitted only when there is no pain,
    no End-Feel entry and no side-to-side difference, so that reference
    values alone are not used to discard clinically relevant findings.
    """
    if value is None:
        return False
    if not _is_number(value) or not _is_number(reference):
        return True
    if abs(value - reference) >= ROM_REFERENCE_DIFFERENCE_THRESHOLD:
        return True
    if has_pain or has_end_feel:
        return True
    if (
        _is_number(contralateral_value)
        and abs(value - contralateral_value) >= ROM_SIDE_DIFFERENCE_THRESHOLD
    ):
        return True
    return False


def build_privacy_review_key(text_fields):
    """Return a widget-key suffix that changes whenever any scanned text changes."""
    joined = "\u0000".join(
        f"{field_name}\u0001{value or ''}" for field_name, value in text_fields.items()
    )
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]


def detect_potential_personal_information(text_fields):
    findings = []
    for field_name, value in text_fields.items():
        text = str(value or "")
        for finding_name, pattern in PRIVACY_PATTERNS.items():
            if pattern.search(text):
                findings.append(f"{field_name}（{finding_name}）")
    return findings


def format_measurement_value(value):
    return str(int(value)) if isinstance(value, (int, float)) else str(value)


def format_rom_display_name(item, reference_value):
    if reference_value is None:
        return str(item)
    if isinstance(reference_value, (int, float)) and float(reference_value).is_integer():
        formatted_reference = str(int(reference_value))
    else:
        formatted_reference = str(reference_value)
    return f"{item}（{formatted_reference}°）"


def format_rom_measurement_help(reference_value, axes):
    """Return tooltip text with the reference ROM and measurement axes."""
    lines = []
    if reference_value is not None:
        lines.append(f"参考可動域：{format_measurement_value(reference_value)}°")
    if axes:
        basic_axis, moving_axis = axes
        lines.append(f"基本軸：{basic_axis}")
        lines.append(f"移動軸：{moving_axis}")
    return "\n\n".join(lines) or None


def format_mmt_display_name(muscle_name, myotome_map=None):
    mapping = MMT_MYOTOME_MAP if myotome_map is None else myotome_map
    myotome = mapping.get(muscle_name)
    return f"{muscle_name}（{myotome}）" if myotome else str(muscle_name)


def format_grip_strength_items(right_strength, left_strength):
    items = []
    if right_strength is not None:
        items.append(f"右 {right_strength:.1f}kg")
    if left_strength is not None:
        items.append(f"左 {left_strength:.1f}kg")
    return items


def calculate_laxity_score(bilateral_results, single_results):
    """Calculate the seven-point generalized joint laxity score."""
    bilateral_score = sum(
        0.5
        for side_results in bilateral_results.values()
        for is_positive in side_results.values()
        if is_positive
    )
    single_score = sum(1.0 for is_positive in single_results.values() if is_positive)
    return min(bilateral_score + single_score, LAXITY_MAX_SCORE)


def _nonnegative_number_or_none(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        numeric_value = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(numeric_value) or numeric_value < 0:
        return None
    return numeric_value


def classify_tug_reference(seconds):
    seconds = _nonnegative_number_or_none(seconds)
    if seconds is None:
        return None
    if seconds < TUG_REFERENCE_CUTOFF_SECONDS:
        return f"参考カットオフ{TUG_REFERENCE_CUTOFF_SECONDS:.1f}秒未満"
    return f"参考カットオフ{TUG_REFERENCE_CUTOFF_SECONDS:.1f}秒以上、総合評価が必要"


def classify_single_leg_stance_reference(seconds):
    seconds = _nonnegative_number_or_none(seconds)
    if seconds is None:
        return None
    if seconds < SINGLE_LEG_STANCE_REFERENCE_SECONDS:
        return (
            f"参考値{SINGLE_LEG_STANCE_REFERENCE_SECONDS:g}秒未満、"
            "静的バランス低下の可能性"
        )
    return f"参考値{SINGLE_LEG_STANCE_REFERENCE_SECONDS:g}秒以上"


def calculate_sebt_composite_score(anterior, posteromedial, posterolateral, limb_length):
    values = [
        _nonnegative_number_or_none(value)
        for value in (anterior, posteromedial, posterolateral, limb_length)
    ]
    if any(value is None for value in values):
        return None
    anterior_value, posteromedial_value, posterolateral_value, limb_length_value = values
    if limb_length_value <= 0:
        return None
    score = (
        (anterior_value + posteromedial_value + posterolateral_value)
        / (limb_length_value * 3)
        * 100
    )
    return round(score, 1)


def calculate_sebt_anterior_asymmetry(right_anterior, left_anterior):
    right_value = _nonnegative_number_or_none(right_anterior)
    left_value = _nonnegative_number_or_none(left_anterior)
    if right_value is None or left_value is None:
        return None
    return round(abs(right_value - left_value), 1)


def classify_sebt_composite_reference(score):
    score = _nonnegative_number_or_none(score)
    if score is None:
        return None
    if score < SEBT_COMPOSITE_REFERENCE_PERCENT:
        return f"参考値{SEBT_COMPOSITE_REFERENCE_PERCENT:g}%未満"
    return f"参考値{SEBT_COMPOSITE_REFERENCE_PERCENT:g}%以上"


def classify_sebt_asymmetry_reference(asymmetry):
    asymmetry = _nonnegative_number_or_none(asymmetry)
    if asymmetry is None:
        return None
    if asymmetry <= SEBT_ANTERIOR_ASYMMETRY_REFERENCE_CM:
        return f"参考値{SEBT_ANTERIOR_ASYMMETRY_REFERENCE_CM:g}cm以下"
    return f"参考値{SEBT_ANTERIOR_ASYMMETRY_REFERENCE_CM:g}cm超"


def build_balance_assessment_lines(
    *,
    tug_seconds=None,
    tug_condition="",
    single_leg_right=None,
    single_leg_left=None,
    sebt_right_composite=None,
    sebt_left_composite=None,
    sebt_anterior_asymmetry=None,
    include_references=False,
):
    lines = []
    tug_value = _nonnegative_number_or_none(tug_seconds)
    if tug_value is not None:
        tug_line = f"TUG：{tug_value:.1f}秒"
        condition = str(tug_condition or "").strip()
        if condition:
            tug_line += f"、{condition}"
        if include_references:
            tug_line += f"（{classify_tug_reference(tug_value)}）"
        lines.append(tug_line)

    single_values = {
        "右": _nonnegative_number_or_none(single_leg_right),
        "左": _nonnegative_number_or_none(single_leg_left),
    }
    measured_single_values = {
        side: value for side, value in single_values.items() if value is not None
    }
    if measured_single_values:
        measurements = "、".join(
            f"{side}{value:.1f}秒" for side, value in measured_single_values.items()
        )
        single_line = f"片脚立位時間（開眼）：{measurements}"
        if include_references:
            if (
                len(measured_single_values) == 2
                and all(
                    value >= SINGLE_LEG_STANCE_REFERENCE_SECONDS
                    for value in measured_single_values.values()
                )
            ):
                single_line += (
                    f"（左右とも参考値{SINGLE_LEG_STANCE_REFERENCE_SECONDS:g}秒以上）"
                )
            else:
                references = "、".join(
                    f"{side}：{classify_single_leg_stance_reference(value)}"
                    for side, value in measured_single_values.items()
                )
                single_line += f"（{references}）"
        lines.append(single_line)

    composite_values = {
        "右": _nonnegative_number_or_none(sebt_right_composite),
        "左": _nonnegative_number_or_none(sebt_left_composite),
    }
    measured_composite_values = {
        side: value for side, value in composite_values.items() if value is not None
    }
    if measured_composite_values:
        measurements = "、".join(
            f"{side}{value:.1f}%" for side, value in measured_composite_values.items()
        )
        composite_line = f"SEBT Composite score：{measurements}"
        if include_references:
            references = "、".join(
                f"{side}：{classify_sebt_composite_reference(value)}"
                for side, value in measured_composite_values.items()
            )
            composite_line += f"（{references}）"
        lines.append(composite_line)

    asymmetry_value = _nonnegative_number_or_none(sebt_anterior_asymmetry)
    if asymmetry_value is not None:
        asymmetry_line = f"SEBT 前方到達左右差：{asymmetry_value:.1f}cm"
        if include_references:
            asymmetry_line += f"（{classify_sebt_asymmetry_reference(asymmetry_value)}）"
        lines.append(asymmetry_line)
    return lines


def summarize_items(items, limit=8):
    if not items:
        return "特記なし"
    summary = "、".join(items[:limit])
    if len(items) > limit:
        summary += f"、ほか{len(items) - limit}件"
    return summary


def summarize_free_text(value, limit=120):
    text = " ".join(str(value or "").split())
    if not text:
        return "特記なし"
    return text if len(text) <= limit else f"{text[:limit]}…"


def normalize_pt_free_text(value):
    return str(value or "").strip()


def build_pt_free_text_instruction(is_reevaluation=False):
    if is_reevaluation:
        return """【PT自由記載の取扱い】
・PT自由記載には、客観的所見、患者申告、PTが明示した解釈・原因仮説が混在する可能性があります。これらを内部的に区別して判断材料にしてください。
・「補足評価結果」「PT推論」「臨床推論」の独立見出しを追加せず、指定された11項目だけを出力してください。
・優先的問題点は必ず3項目とし、各行を全角の「＃1」「＃2」「＃3」で開始してください。
・PTが測定・観察・確認した内容と患者本人から聴取した内容を区別し、患者申告をPTの客観所見へ変換せず、PTの観察所見を患者申告として扱わないでください。
・PT自由記載が「入力なし」の場合は、入力されていない推論を作らないでください。
・原文より因果関係や確信度を強めず、推論を事実として断定しないでください。
・数値、単位、左右、身体部位、検査名を変更せず、入力されていない所見や診断名を追加しないでください。
・構造化入力とPT自由記載が矛盾する場合は、どちらかへ統合したり、片方を削除したりせず、矛盾を勝手に解決しないでください。
・【実施プログラム】には、計画書更新用カルテ内容に記載されていないプログラムを追加しないでください。"""

    return """【PT自由記載の統合と理学療法評価】
・PT自由記載にある客観所見と患者申告は、「補足評価結果」という独立項目を作らず、該当する既存の評価項目へ統合してください。
・疼痛・圧痛・疼痛誘発動作・疼痛の患者申告は「疼痛：」、追加ROM・筋短縮・End-Feel・FFD・SLR・Thomasテスト・Elyテストは「関節可動域：」、追加MMT・筋収縮・筋萎縮・握力・筋持久力は「筋力：」へ統合してください。
・しびれ・感覚鈍麻・反射・筋緊張・神経症状は「感覚：」などの神経学的項目、片脚立位・TUG・SEBT・姿勢制御・動揺は「バランス評価：」、追加検査と陽性・陰性結果は「スペシャルテスト：」へ統合してください。
・立脚期・歩幅・跛行・Trendelenburg徴候・Knee-in・立ち上がり・階段・代償動作は「動作観察：」、更衣・入浴・歩行・仕事・スポーツ・家事などの活動制限は「ADL：」へ統合してください。
・明確な既存分類がない客観所見だけを「その他評価：」へ記載し、安易に使用しないでください。
・構造化入力と自由記載の同じ所見は1つの項目内で自然な文章にまとめ、同じ所見を複数項目へ重複して記載しないでください。「補足評価」という名称を電子カルテへ残してはいけません。
・PT自由記載の箇条書きや短文メモは、記号をそのまま残さず、内容を変えない範囲で該当項目内の簡潔で自然な文章へ整えてください。
・患者本人から聴取した内容は「患者は〜と訴えた」「〜との申告あり」など情報源を保持し、患者申告をPTの観察所見へ変換せず、PTの観察所見を患者申告として扱わないでください。
・数値、単位、左右、身体部位、動作、検査名を変更せず、入力されていない所見・診断名・因果関係を追加しないでください。
・構造化入力と自由記載が矛盾する場合は勝手に統一せず、重要な場合は「入力内容間で所見の不一致あり」など事実だけを記載してください。
・「補足評価結果：」「PT推論：」「臨床推論：」の独立見出しは出力してはいけません。
・PT自由記載内の臨床推論は独立出力せず、疼痛、ROM、筋力、感覚、バランス、スペシャルテスト、姿勢・動作・歩行、ADL、患者申告と統合して、必ず「理学療法評価：」へ反映してください。
・理学療法評価は本文約200文字、原則150～250文字の1つの自然な段落とし、箇条書きや所見の単純な羅列にしないでください。情報が少ない場合は無理に水増しせず、得られた情報の範囲で簡潔に記載してください。
・重要な所見とADL・活動制限の関連を慎重に解釈し、「可能性がある」「影響していると考える」など非断定的に表現してください。原文より確信度を高めず、治療プログラムを細かく羅列しないでください。
・PT自由記載が入力なしでも、測定された構造化評価を統合した理学療法評価を作成してください。未測定内容を推測してはいけません。
・参考可動域は実測値ではなく、それだけで正常・異常を断定してはいけません。MMTの筋名に髄節レベル（神経根・神経支配）を付記しないでください。
・理学療法評価の後に「優先的問題点：」を置き、必ず3行を全角の「＃1」「＃2」「＃3」で開始してください。"""


def _find_colon_heading(text, heading):
    if not text:
        return None
    normalized_heading = str(heading or "").strip().rstrip("：:")
    if not normalized_heading:
        return None
    return re.search(
        rf"^[ \t]*{re.escape(normalized_heading)}[：:][ \t]*(?=\r?$)",
        str(text),
        re.MULTILINE,
    )


def extract_colon_heading_body(text, heading):
    """Extract an unindented colon-heading body, returning None when absent."""
    heading_match = _find_colon_heading(text, heading)
    if heading_match is None:
        return None

    remaining_text = str(text)[heading_match.end():]
    next_heading_match = UNINDENTED_OUTPUT_HEADING_PATTERN.search(remaining_text)
    if next_heading_match is not None:
        remaining_text = remaining_text[:next_heading_match.start()]
    return remaining_text.strip()


def contains_bullet_only_content(text):
    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    return bool(lines) and all(BULLET_LINE_PATTERN.match(line) for line in lines)


def _find_rehabilitation_plan_start(response_text):
    for match in BRACKETED_HEADING_PATTERN.finditer(response_text or ""):
        if match.group(1).strip() in REHABILITATION_PLAN_HEADINGS:
            return match.start()
    return None


def validate_physical_therapy_evaluation(response_text):
    """Return structural warnings without judging clinical validity."""
    response_text = str(response_text or "")
    warnings = []
    heading_match = _find_colon_heading(response_text, "理学療法評価")
    body = extract_colon_heading_body(response_text, "理学療法評価")

    if heading_match is None:
        warnings.append("理学療法評価")
    else:
        plan_start = _find_rehabilitation_plan_start(response_text)
        if plan_start is not None and heading_match.start() > plan_start:
            warnings.append("理学療法評価（計画書部分より前）")
        if not body:
            warnings.append("理学療法評価（本文なし）")
        else:
            if contains_bullet_only_content(body):
                warnings.append("理学療法評価（文章形式）")
            body_length = len(re.sub(r"\s+", "", body))
            if not (
                PHYSICAL_THERAPY_EVALUATION_MIN_LENGTH
                <= body_length
                <= PHYSICAL_THERAPY_EVALUATION_MAX_LENGTH
            ):
                warnings.append("理学療法評価（150～250文字）")

    for heading in DEPRECATED_REASONING_HEADINGS:
        if re.search(
            rf"^[ \t]*{re.escape(heading)}[：:]",
            response_text,
            re.MULTILINE,
        ):
            warnings.append(f"{heading}（廃止見出し）")
    return warnings


def extract_rehabilitation_plan_section(response_text):
    """Return the unchanged rehabilitation-plan portion of a Japanese AI response."""
    if not response_text:
        return None

    heading_matches = list(BRACKETED_HEADING_PATTERN.finditer(response_text))
    start_match = next(
        (
            match
            for match in heading_matches
            if match.group(1).strip() in REHABILITATION_PLAN_HEADINGS
        ),
        None,
    )

    # Reevaluation responses currently contain only plan fields and begin with
    # 【疼痛について】, without a separate 【計画書用】 wrapper.
    if start_match is None:
        start_match = next(
            (
                match
                for match in heading_matches
                if match.group(1).strip() == "疼痛について"
            ),
            None,
        )
    if start_match is None:
        return None

    section_end = len(response_text)
    for match in heading_matches:
        if match.start() <= start_match.start():
            continue
        heading = match.group(1).strip()
        if heading not in REHABILITATION_PLAN_CONTENT_HEADINGS:
            section_end = match.start()
            break

    section = response_text[start_match.start():section_end]
    if not response_text[start_match.end():section_end].strip():
        return None
    return section


def build_plan_translation_prompt(plan_text, target_language):
    return f"""以下の区切り内にある日本語のリハビリテーション計画書だけを{target_language}へ翻訳してください。

【翻訳条件】
・医療内容を追加・削除・要約・推測しないでください。
・診断名、症状、左右、数値、単位、頻度、回数を変更しないでください。
・箇条書き、番号、見出し構造を可能な限り維持してください。
・固有名詞や医学用語は、医学的な意味が変わらないように翻訳してください。
・日本語原文にない注意事項、治療内容、評価結果を追加しないでください。
・翻訳文だけを返してください。説明や前置きは不要です。
・読みやすく自然な患者向け表現にしつつ、自然さより医学的意味の保持を優先してください。

<<<REHABILITATION_PLAN_START>>>
{plan_text}
<<<REHABILITATION_PLAN_END>>>"""


def is_plan_translation_usable(plan_text, translated_text):
    if not translated_text or not translated_text.strip():
        return False
    normalized_source = plan_text.strip()
    normalized_translation = translated_text.strip()
    if normalized_translation == normalized_source:
        return False
    return len(normalized_translation) >= 10


def extract_section_body(response_text, headings):
    heading_pattern = "|".join(re.escape(heading) for heading in headings)
    section_match = re.search(
        rf"(?:【\s*)?(?:{heading_pattern})(?:\s*】)?\s*(.*?)(?=\n\s*【|\Z)",
        response_text,
        re.DOTALL,
    )
    if section_match is None:
        return None
    return section_match.group(1)


def count_priority_problem_items(response_text):
    section_body = extract_section_body(response_text, PRIORITY_PROBLEM_HEADINGS)
    if section_body is None:
        return None
    return len(PRIORITY_PROBLEM_ITEM_PATTERN.findall(section_body))


def count_fullwidth_priority_problem_items(response_text):
    section_body = extract_section_body(response_text, PRIORITY_PROBLEM_HEADINGS)
    if section_body is None:
        return None
    return len(FULLWIDTH_PRIORITY_PROBLEM_ITEM_PATTERN.findall(section_body))


def has_fullwidth_priority_problem_sequence(response_text):
    section_body = extract_section_body(response_text, PRIORITY_PROBLEM_HEADINGS)
    if section_body is None:
        return False
    numbers = FULLWIDTH_PRIORITY_PROBLEM_ITEM_PATTERN.findall(section_body)
    normalized_numbers = [
        number.translate(str.maketrans("１２３４５６７８９", "123456789"))
        for number in numbers
    ]
    return normalized_numbers == ["1", "2", "3"]


def count_program_items(response_text):
    section_body = extract_section_body(response_text, PROGRAM_HEADINGS)
    if section_body is None:
        return None
    return len(PROGRAM_ITEM_PATTERN.findall(section_body))


def validate_ai_output(
    response_text,
    is_reevaluation,
    require_balance=False,
    has_pt_free_text=False,
):
    response_text = str(response_text or "")
    _ = has_pt_free_text  # Retained for backwards-compatible callers.
    requirements = REEVALUATION_OUTPUT_REQUIREMENTS if is_reevaluation else INITIAL_OUTPUT_REQUIREMENTS
    missing_items = [
        item_name
        for item_name, markers in requirements.items()
        if not any(marker in response_text for marker in markers)
    ]
    priority_problem_count = count_priority_problem_items(response_text)
    if priority_problem_count != 3:
        missing_items.append("優先的問題点（3項目）")
    else:
        if not has_fullwidth_priority_problem_sequence(response_text):
            missing_items.append("優先的問題点（＃1～＃3形式）")

    if is_reevaluation:
        program_count = count_program_items(response_text)
        if program_count is not None and program_count > 5:
            missing_items.append("実施プログラム（5行以内）")
    else:
        if require_balance and "バランス評価" not in response_text:
            missing_items.append("バランス評価")
        missing_items.extend(validate_physical_therapy_evaluation(response_text))
    output_length = len(response_text.strip())
    return missing_items, output_length < OUTPUT_MIN_LENGTH, output_length > OUTPUT_MAX_LENGTH


def classify_gemini_error(error):
    error_type = type(error).__name__.lower()
    error_message = str(error).lower()
    status_values = []
    for attribute_name in ("code", "status_code"):
        value = getattr(error, attribute_name, None)
        if callable(value):
            try:
                value = value()
            except Exception:
                value = None
        if value is not None:
            status_values.append(str(value).lower())
    signature = " ".join([error_type, error_message, *status_values])

    if any(
        marker in signature
        for marker in (
            "api key not valid",
            "api_key_invalid",
            "unauthenticated",
            "authentication",
            "permissiondenied",
            "permission denied",
            "401",
            "403",
        )
    ):
        return (
            "error",
            "Gemini APIの認証に失敗した可能性があります。"
            "APIキーが正しいか、無効化されていないかを確認してください。",
        )
    if any(marker in signature for marker in ("resourceexhausted", "rate limit", "quota", "429", "too many requests")):
        return (
            "warning",
            "Gemini APIの利用上限、レート制限、またはQuotaを超過した可能性があります。"
            "時間をおいて再試行し、利用状況を確認してください。",
        )
    if any(
        marker in signature
        for marker in ("deadlineexceeded", "timeout", "timed out", "connection", "network", "serviceunavailable", "unavailable", "503", "dns")
    ):
        return (
            "warning",
            "Gemini APIとの通信に失敗、またはタイムアウトした可能性があります。"
            "ネットワーク状態を確認し、しばらく後に再試行してください。",
        )
    if any(marker in signature for marker in ("notfound", "not found", "invalidargument", "badrequest", "404")):
        return (
            "error",
            "選択したGeminiモデル名またはリクエスト設定が無効であるか、"
            "このAPIキーで利用できない可能性があります。モデル設定を確認してください。",
        )
    return (
        "error",
        "Gemini APIの呼び出し中に予期しないエラーが発生しました。"
        "入力内容とモデル設定を確認し、しばらく後に再試行してください。",
    )


def response_may_be_blocked_by_safety(response):
    try:
        safety_values = []
        prompt_feedback = getattr(response, "prompt_feedback", None)
        if prompt_feedback is not None:
            safety_values.append(getattr(prompt_feedback, "block_reason", ""))
        for candidate in getattr(response, "candidates", None) or []:
            safety_values.append(getattr(candidate, "finish_reason", ""))
    except Exception:
        return False
    safety_summary = " ".join(str(value).upper() for value in safety_values)
    return any(marker in safety_summary for marker in ("SAFETY", "PROHIBITED", "BLOCKLIST", "RECITATION", "SPII"))


def build_output_file_name(joint, is_reevaluation, generated_at):
    """Return a download file name such as PTカルテ_20261026_200512_膝関節_初回評価.txt."""
    mode = "計画書更新" if is_reevaluation else "初回評価"
    safe_joint = re.sub(r'[\\/:*?"<>|\s]+', "_", str(joint or "部位未選択"))
    return f"PTカルテ_{generated_at:%Y%m%d_%H%M%S}_{safe_joint}_{mode}.txt"


def format_used_models(used_model, protocol_model=None):
    """使用したAIモデルを「カルテ・計画書：〇〇／プロトコール検索：〇〇」の形にする。"""
    parts = []
    if used_model:
        parts.append(f"カルテ・計画書：{used_model}")
    if protocol_model:
        parts.append(f"プロトコール検索：{protocol_model}")
    return "／".join(parts)


def build_output_download_text(display_text, *, joint, is_reevaluation, generated_at, used_models=""):
    """Return the saved text with a short header; patient identifiers are not added."""
    mode = "計画書更新" if is_reevaluation else "初回評価"
    header = (
        "【AI生成の下書き】医療者が内容を確認・修正してから使用してください。\n"
        f"生成日時：{generated_at:%Y/%m/%d %H:%M:%S}（日本時間）\n"
        f"評価部位：{joint}\n"
        f"モード：{mode}\n"
        + (f"使用したAIモデル：{used_models}\n" if used_models else "")
        + "----------------------------------------\n"
    )
    return header + str(display_text or "")


def build_auto_download_html(text, file_name):
    """Return a tiny HTML/JS snippet that saves text as a UTF-8 (BOM) file."""
    encoded_text = base64.b64encode(("\ufeff" + str(text)).encode("utf-8")).decode("ascii")
    return f"""<script>
(function () {{
  try {{
    const binary = atob({json.dumps(encoded_text)});
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    const blob = new Blob([bytes], {{ type: "text/plain;charset=utf-8" }});
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = {json.dumps(str(file_name))};
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () {{ URL.revokeObjectURL(url); }}, 10000);
  }} catch (error) {{
    console.error("auto download failed", error);
  }}
}})();
</script>"""


# --- MMTの左右比較 ---
# 同じグレードでも左右差があることがあるため、右と左の間に比較記号を選べるようにする
MMT_GRADE_ORDER = ("0", "1", "2", "3-", "3", "3+", "4", "5")
MMT_COMPARISON_OPTIONS = ("＞", "＝", "＜")


def format_mmt_prompt_item(
    muscle_name,
    right=None,
    left=None,
    comparison=None,
    median=None,
    right_pain=False,
    left_pain=False,
    median_pain=False,
):
    """Geminiへ送るMMTの1項目を作る。未測定ならNoneを返す。

    例：棘上筋(右4＞左4)、棘上筋(右4、左5)、棘上筋(右4)、体幹屈筋群(4)
    測定時に疼痛があれば、そのグレードの後ろに「（疼痛あり）」をつける。例：棘上筋(右4（疼痛あり）＞左4)
    """
    def grade_text(grade, has_pain):
        return f"{grade}（疼痛あり）" if has_pain else f"{grade}"

    if median is not None:
        return f"{muscle_name}({grade_text(median, median_pain)})"
    if right is not None and left is not None:
        separator = comparison if comparison in MMT_COMPARISON_OPTIONS else "、"
        return f"{muscle_name}(右{grade_text(right, right_pain)}{separator}左{grade_text(left, left_pain)})"
    if right is not None:
        return f"{muscle_name}(右{grade_text(right, right_pain)})"
    if left is not None:
        return f"{muscle_name}(左{grade_text(left, left_pain)})"
    return None


def format_mmt_table_cell(grade, has_pain=False):
    """MMTの表の1マス。例：4(痛)。未測定は「－」（ROMの表と同じ書き方）。"""
    if grade is None or grade == "":
        return "－"
    return f"{grade}(痛)" if has_pain else str(grade)


def has_mmt_comparison_conflict(right, left, comparison):
    """グレードの大小と比較記号が食い違っていればTrueを返す（例：右5・左4なのに「＜」）。"""
    if comparison not in MMT_COMPARISON_OPTIONS or right is None or left is None:
        return False
    if right not in MMT_GRADE_ORDER or left not in MMT_GRADE_ORDER:
        return False
    right_rank = MMT_GRADE_ORDER.index(right)
    left_rank = MMT_GRADE_ORDER.index(left)
    if right_rank == left_rank:
        # 同じグレード内の左右差を表すため、どの記号でも矛盾しない
        return False
    expected = "＞" if right_rank > left_rank else "＜"
    return comparison != expected


def build_pt_free_text(supplementary_evaluation, pt_reasoning):
    """補足評価とPT推論を、見出しつきの1つの自由記載にまとめる（空欄は含めない）。"""
    parts = []
    if str(supplementary_evaluation or "").strip():
        parts.append(f"［補足評価］{str(supplementary_evaluation).strip()}")
    if str(pt_reasoning or "").strip():
        parts.append(f"［PT推論］{str(pt_reasoning).strip()}")
    return "\n".join(parts)


# --- ROM・MMTの表形式出力 ---
# 電子カルテは文字だけなので、等幅フォントで列がそろうよう半角スペースで幅を合わせ、
# 等幅でない画面でも読めるよう列の間に「｜」を入れる
ROM_TABLE_MARKER = "［ROM表］"
MMT_TABLE_MARKER = "［MMT表］"


def text_display_width(text):
    """全角を2、半角を1として文字列の表示幅を返す。"""
    import unicodedata

    return sum(2 if unicodedata.east_asian_width(ch) in ("F", "W", "A") else 1 for ch in str(text))


def build_text_table(headers, rows, indent="　"):
    """見出しと行から、列をそろえた文字の表（行のリスト）を作る。行がなければ空リスト。"""
    if not rows:
        return []
    table = [list(map(str, headers))] + [[str(cell) for cell in row] for row in rows]
    widths = [max(text_display_width(row[i]) for row in table) for i in range(len(headers))]
    lines = []
    for row in table:
        cells = [cell + " " * (widths[i] - text_display_width(cell)) for i, cell in enumerate(row)]
        lines.append(indent + " ｜ ".join(cells).rstrip())
    return lines


def format_rom_table_cell(value, has_pain=False, end_feel=None):
    """ROMの1マス。例：120°(痛)[骨・筋]。未測定は「－」。"""
    if value is None or value == "":
        return "－"
    if isinstance(value, (int, float)):
        text = f"{format_measurement_value(value)}°"
    else:
        # 結帯動作（Th4-8など）は角度ではないので°をつけない
        text = str(value)
    if has_pain:
        text += "(痛)"
    if end_feel:
        text += f"[{'・'.join(end_feel)}]"
    return text


def insert_measurement_table(text, heading, marker, table_lines, fallback_before="理学療法評価："):
    """AI出力の目印行を表に置き換える。目印がなければ見出しの直後、見出しもなければ理学療法評価の前に入れる。"""
    if not table_lines:
        return text.replace(f"　{marker}\n", "").replace(marker, "")
    table_block = "\n".join(table_lines)
    lines = text.split("\n")
    for index, line in enumerate(lines):
        if marker in line:
            lines[index] = table_block
            return "\n".join(lines)
    for index, line in enumerate(lines):
        if line.strip() == heading:
            lines.insert(index + 1, table_block)
            return "\n".join(lines)
    for index, line in enumerate(lines):
        if line.strip().startswith(fallback_before):
            lines[index:index] = [heading, table_block]
            return "\n".join(lines)
    return text


# --- プロトコールのWeb検索（Google検索グラウンディング） ---
# 無料枠のAPIキーでは gemini-3 系の検索グラウンディングが使えないため、
# 検索は無料枠でも使える gemini-2.5-flash で行う（2026年12月時点の料金ページで確認）
PROTOCOL_SEARCH_MODEL = "gemini-2.5-flash"
PROTOCOL_MAX_SOURCES = 8


def build_protocol_prompt(keyword, base_date):
    """プロトコール検索用の指示文。患者の評価データは含めず、キーワードと基準日だけを使う。"""
    date_text = base_date.strftime("%Y/%m/%d") if hasattr(base_date, "strftime") else str(base_date)
    return f"""あなたは整形外科リハビリテーションのエビデンスに詳しい理学療法士です。Google検索を使い、次のキーワードに関するリハビリテーションプロトコールを調べて日本語でまとめてください。
キーワード：{str(keyword).strip()}
基準日：{date_text}
【条件】
・基準日時点で公開されている情報のうち、最新でエビデンスレベルの高いもの（診療ガイドライン、システマティックレビュー・メタアナリシス、ランダム化比較試験、学会・専門機関の公式プロトコール）を優先してください。基準日より後に公開された情報は使わないでください。
・時期（受傷後・術後の週数など）ごとに見出しの行を作り、「■ 術後0〜2週：見出し」「■ 術後2〜6週：見出し」「■ 術後12週以降：見出し」のように、行の先頭を「■」、時期を起算日からの経過週数（難しい場合は経過月数）で、前の時期と切れ目なく書いてください。具体的な年月日はアプリが付けるため、書かないでください。
・見出しごとに、その時期の目標、主な運動内容、次の段階へ進む基準、注意点・禁忌を、箇条書きで簡潔にまとめてください（全体で600文字程度まで）。
・各内容には根拠となる出典（団体名または著者、タイトル、発行年）とエビデンスの種類（ガイドラインの推奨度、システマティックレビュー、RCTなど）を付けてください。
・検索で確認できなかった内容や、出典がはっきりしない内容は【要確認】と明記し、推測で補わないでください。
・強調記号（アスタリスクなど）は使わず、挨拶や前置きは不要です。
・個々の患者への適用は、担当医・担当理学療法士が判断する前提で書いてください。"""


def extract_grounding_sources(response, limit=PROTOCOL_MAX_SOURCES):
    """検索グラウンディングの参照元（タイトル・URL）を重複なしで取り出す。"""
    sources = []
    seen = set()
    try:
        candidates = getattr(response, "candidates", None) or []
        for candidate in candidates:
            metadata = getattr(candidate, "grounding_metadata", None)
            for chunk in getattr(metadata, "grounding_chunks", None) or []:
                web = getattr(chunk, "web", None)
                uri = getattr(web, "uri", None)
                if not uri or uri in seen:
                    continue
                seen.add(uri)
                title = getattr(web, "title", None) or getattr(web, "domain", None) or "（タイトル不明）"
                sources.append((str(title), str(uri)))
                if len(sources) >= limit:
                    return sources
    except Exception:
        return sources
    return sources


# --- プロトコールの週数に具体的な日付を付ける ---
# 日付の計算はAIに任せず、アプリが起算日（手術日・受傷日など）から行う。
# 出典の「12週のRCT」などに誤って日付を付けないよう、時期の見出し行だけを対象にする。
_PERIOD_UNIT = r"(?:週|[かカヶケヵ箇]月|日|年)"
_PERIOD_DASH = r"[〜～~\-－–—−‐ー]"
_PERIOD_PATTERN = re.compile(
    r"(?<![\d.月週])(?P<ordinal>第)?(?P<first>\d{1,3})\s*"
    rf"(?:(?P<first_unit>{_PERIOD_UNIT})(?P<first_mark>間?目?))?"
    rf"(?:\s*(?:{_PERIOD_DASH}|から)\s*第?(?P<last>\d{{1,3}})\s*(?P<last_unit>{_PERIOD_UNIT})(?P<last_mark>間?目?))?"
    rf"(?P<suffix>\s*(?:以降|以後|以内|まで|から|{_PERIOD_DASH}))?"
)
_PERIOD_PREFIX = r"(?:術後|手術後|受傷後|発症後|損傷後|固定後|開始後)"
# 「■ …」「フェーズ1 …」などの見出し行
_PHASE_HEADING_PATTERN = re.compile(r"^[\s*]*(?:[■◆▼□【]|#+\s|フェーズ|ステージ|Phase|第\s*\d+\s*(?:期|相))", re.IGNORECASE)
# 「術後0〜2週：…」のように、行の先頭が時期で始まる見出し行
_LEADING_PERIOD_PATTERN = re.compile(rf"^[\s*・●\-]*(?P<prefix>{_PERIOD_PREFIX})?\s*(?=第?\d)")
_NON_PHASE_HEADING_PATTERN = re.compile(r"出典|文献|エビデンス|根拠|参考|術前")
_PHASE_HEADING_MAX_LENGTH = 80


def _add_period(start_date, amount, unit):
    """起算日に「週・か月・日・年」を足した日付を返す。月末をまたぐ場合はその月の末日にする。"""
    if unit == "週":
        return start_date + datetime.timedelta(days=7 * amount)
    if unit == "日":
        return start_date + datetime.timedelta(days=amount)
    months = amount * 12 if unit == "年" else amount
    month_index = start_date.month - 1 + months
    year, month = start_date.year + month_index // 12, month_index % 12 + 1
    return datetime.date(year, month, min(start_date.day, calendar.monthrange(year, month)[1]))


def _period_marks(match):
    """時期の後ろに付く「間」「目」を取り出す（例：2週間→「間」、3週目→「目」）。"""
    return (match["first_mark"] or "") + (match["last_mark"] or "")


def _format_period_dates(match, start_date):
    """見出しの時期（正規表現の一致結果）を日付の文字列にする。計算できなければ None。"""
    first, last = int(match["first"]), match["last"]
    last_unit = match["last_unit"] or match["first_unit"]
    first_unit = match["first_unit"] or last_unit
    if not first_unit:
        return None
    suffix = (match["suffix"] or "").strip()
    # 「第3週」「3週目」は3番目の週（経過2週〜3週の前日）を指す。日数は「術後1日目＝翌日」と数える
    is_nth = bool(match["ordinal"] or "目" in _period_marks(match)) and first > 0 and first_unit != "日"
    start = _add_period(start_date, first - 1 if is_nth else first, first_unit)
    if last is not None:
        end = _add_period(start_date, int(last), last_unit)
    elif is_nth:
        end = _add_period(start_date, first, first_unit)
    else:
        end = start
    if is_nth:
        end -= datetime.timedelta(days=1)
    if end < start:
        return None
    start_text, end_text = f"{start:%Y/%m/%d}", f"{end:%Y/%m/%d}"
    if suffix in ("以内", "まで"):
        return f"〜{end_text}" if last is None else f"{start_text}〜{end_text}"
    if suffix and last is None:
        return f"{start_text}〜"
    if "間" in _period_marks(match) and last is None:
        return f"{start_date:%Y/%m/%d}〜{end_text}"  # 「術後2週間」は起算日からの2週間
    if start == end:
        return start_text
    return f"{start_text}〜{end_text}" + ("以降" if suffix in ("以降", "以後") else "")


def _find_heading_period(line):
    """時期の見出し行なら、時期の部分の一致結果を返す。見出しでなければ None。"""
    if len(line) > _PHASE_HEADING_MAX_LENGTH or _NON_PHASE_HEADING_PATTERN.search(line):
        return None
    if _PHASE_HEADING_PATTERN.match(line):
        for match in _PERIOD_PATTERN.finditer(line):
            if match["first_unit"] or match["last_unit"]:
                return match
        return None
    leading = _LEADING_PERIOD_PATTERN.match(line)
    if not leading:
        return None
    match = _PERIOD_PATTERN.match(line, leading.end())
    if not match or not (match["first_unit"] or match["last_unit"]):
        return None
    # 「2〜3週に1回」「6週間の運動」などの説明文は、見出しではないので除く
    if not (leading["prefix"] or (match["last"] and "間" not in _period_marks(match))):
        return None
    return match if re.match(r"[\s*]*(?:$|[：:（(])", line[match.end():]) else None


def add_dates_to_protocol(protocol_text, start_date):
    """プロトコールの時期の見出しに具体的な日付を付け、(文章, 日付を付けた数) を返す。"""
    lines = []
    dated_count = 0
    for line in str(protocol_text).splitlines():
        match = _find_heading_period(line)
        try:
            dates = _format_period_dates(match, start_date) if match else None
        except (OverflowError, ValueError):
            dates = None
        if dates:
            before, after = line[:match.end()], line[match.end():]
            in_brackets = before.count("（") + before.count("(") > before.count("）") + before.count(")")
            line = f"{before}／{dates}{after}" if in_brackets else f"{before}（{dates}）{after}"
            dated_count += 1
        lines.append(line)
    return "\n".join(lines), dated_count


def resolve_protocol_start_date(keyword, start_date, onset_date):
    """週数を数え始める日を決め、(日付, 呼び名) を返す。決められなければ (None, "")。

    起算日が空欄なら発症日を使う。ただし術後のキーワードでは、発症日と手術日が
    違うことが多く誤った日付になるため、発症日では代用しない。
    """
    if start_date is not None:
        return start_date, "入力した起算日"
    if "術" in str(keyword or "") or onset_date is None:
        return None, ""
    return onset_date, "発症日"


def build_protocol_section(keyword, base_date, protocol_text, sources, start_date=None, start_label=""):
    """出力の最後に付ける【参考プロトコール】の文章を作る。start_date があれば週数に日付を付ける。"""
    if start_date is None:
        date_note = "具体的な日付：起算日（手術日など）が未入力のため、週数だけを表示しています。"
    else:
        protocol_text, dated_count = add_dates_to_protocol(protocol_text, start_date)
        date_note = (
            f"具体的な日付：{start_date:%Y/%m/%d}（{start_label or '起算日'}）を0週として計算した目安です。"
            if dated_count
            else "具体的な日付：時期の見出しを読み取れなかったため、付けられませんでした【要確認】"
        )
    date_text = base_date.strftime("%Y/%m/%d") if hasattr(base_date, "strftime") else str(base_date)
    lines = [
        f"【参考プロトコール：{str(keyword).strip()}（基準日 {date_text}）】",
        date_note,
        str(protocol_text).strip(),
    ]
    if sources:
        lines.append("参照したWebページ（Google検索）：")
        lines.extend(f"・{title} {uri}" for title, uri in sources)
    else:
        lines.append("参照したWebページ：検索結果の出典を取得できませんでした【要確認】")
    lines.append("※AIがWeb検索をもとに要約した参考情報です。使用前に原典で内容・版数・発行年を確認してください。")
    return "\n".join(lines)


# --- 出力品質のための共通ルール（過去出力44件の点検結果から追加） ---
def build_output_quality_instruction(is_reevaluation=False):
    """項目の中身・文体・表記・病名の追加禁止などの共通ルールを返す。"""
    common = """【記載ルール（共通）】
・数値（NRS、ROM、MMT、握力、バランス評価）と左右は入力どおりに扱い、入力された数値や左右比較記号（＞・＝・＜）にない左右差や程度（「特に右側で」など）を書かないでください。
・入力データにない病名・合併症・既往歴・生活状況・復職時期などを追加しないでください。
・表記は「頸部」で統一し、所見がない場合は「特記なし」と書いてください。NPなどの略語は使わないでください。
・文字数の指示（「〜文字以内」など）や条件の文章そのものは出力に含めないでください。"""
    plan_rules = """
・計画書の短期目標・長期目標は「〜できる」「〜の改善」などの形で書き、「です・ます調」にしないでください。「です・ます調」にするのは参加制限・機能障害に対する具体的な対応方針の2項目だけです。
・計画書の各項目は、評価データ（または計画書更新用カルテ内容）に書かれた内容だけをもとに作成してください。"""
    if is_reevaluation:
        return common + plan_rules + """
・【疼痛について】【筋力について】【感覚異常について】【可動域について】は20文字以内に収め、「他部門と情報相違あり」のような情報の出どころの説明は書かないでください。"""
    return common + """
・電子カルテ用はすべて「である調」で書いてください（理学療法評価も含む）。
・各評価項目には、その項目の内容だけを書いてください。疼痛には疼痛の部位・性質・経過だけ、感覚には感覚検査の結果としびれ等の申告だけを書きます。筋緊張・反射・画像所見・運動量などは、該当する項目または理学療法評価へ書いてください。
・感覚検査で異常がなくても、しびれ等の申告がある場合は「感覚検査では特記なし。〜のしびれの申告あり」のように両方を書いてください。
・ADLには日常生活・仕事・スポーツでの動作の制限だけを書き、扁平足・変形・アライメントなどの観察所見は「動作観察：」または該当する項目へ書いてください。""" + plan_rules


INSTRUCTION_LEFTOVER_PATTERN = re.compile(r"[（(][^（）()\n]{0,20}\d+\s*文字(?:以内|程度)[^（）()\n]{0,20}[）)]")


def find_instruction_leftovers(response_text):
    """出力に残った「（100文字以内）」などの指示文を返す。"""
    return INSTRUCTION_LEFTOVER_PATTERN.findall(str(response_text or ""))


def format_reflex_prompt_items(reflex_results, segment_reflexes):
    """腱反射の入力を「膝蓋腱反射(L4)：右正常(＋)、左低下(±)」の形の文字列リストにする。

    reflex_results は {"右": {反射名: グレード}, "左": {...}}。未測定（None）の側は書かない。
    """
    items = []
    for level, reflex_name in segment_reflexes.items():
        parts = [
            f"{side}{reflex_results.get(side, {}).get(reflex_name)}"
            for side in ("右", "左")
            if reflex_results.get(side, {}).get(reflex_name)
        ]
        if parts:
            items.append(f"{reflex_name}({level})：{'、'.join(parts)}")
    return items


def group_rom_items(items, group_by_item, default_group):
    """ROMの項目を関節（グループ）ごとにまとめる。順番は最初に出てきた順。

    戻り値は [(グループ名, [項目, ...]), ...]。グループが決まっていない項目は default_group に入れる。
    """
    groups = {}
    for item in items:
        groups.setdefault(group_by_item.get(item, default_group), []).append(item)
    return list(groups.items())


def count_entered_values(state, keys):
    """session_state のうち、値が入っている（None・空欄でない）キーの数を数える。"""
    return sum(1 for key in keys if state.get(key) not in (None, ""))


def build_sit_to_stand_line(
    *,
    findings_right=(),
    findings_left=(),
    findings_common=(),
    five_times_seconds=None,
    cs30_count=None,
    condition="",
):
    """立ち上がり動作の観察・測定をGeminiへ送る1行にまとめる。何もなければ空文字。"""
    parts = []
    seconds = _nonnegative_number_or_none(five_times_seconds)
    if seconds is not None:
        parts.append(f"5回立ち上がりテスト{seconds:.1f}秒")
    count = _nonnegative_number_or_none(cs30_count)
    if count is not None:
        parts.append(f"CS-30 {int(count)}回")
    condition_text = str(condition or "").strip()
    if parts and condition_text:
        parts[-1] += f"（条件：{condition_text}）"
    elif condition_text:
        parts.append(f"条件：{condition_text}")
    parts.extend(findings_common)
    if findings_right:
        parts.append("右下肢：" + "・".join(findings_right))
    if findings_left:
        parts.append("左下肢：" + "・".join(findings_left))
    return "、".join(parts)


def split_check_items(items):
    """ADLチェック項目を「ADL制限（〜困難）」と「観察所見（姿勢・変形・歩行など）」に分ける。"""
    adl_items = [item for item in items if "困難" in item]
    observation_items = [item for item in items if "困難" not in item]
    return adl_items, observation_items


# --- Geminiモデルの自動切り替え ---
# 無料キーでも使えるFlash系を新しい順に試す。モデル名の廃止・名称変更や、
# モデルごとの無料枠の上限・混雑に当たったときは、次の候補へ自動で切り替える。
# 通常は「このキーで使えるモデル一覧」を版数の新しい順に並べるため、新モデルが出ても表の更新は不要。
# 下の表は一覧を取得できなかったときの控え（2026年12月に公式の更新履歴・料金ページをもとに作成）。
PREFERRED_GEMINI_MODELS = (
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3-flash-preview",
    "gemini-2.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
)
# 非推奨で、新しいモデルへ転送されるもの。試しても同じモデルに当たるだけなので自動では選ばない
# （2026/10/08 更新履歴：3.7-flash→3.8-flash、3.5-flash→3.6-flash）
RETIRED_GEMINI_MODELS = ("gemini-3.7-flash", "gemini-3.5-flash")
# 検索グラウンディング（プロトコール検索）用。無料枠で検索が使えると確認できた2.5 Flashを先頭にする
PREFERRED_SEARCH_MODELS = ("gemini-2.5-flash", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-2.5-flash-lite")
_EXCLUDED_MODEL_WORDS = ("image", "tts", "live", "audio", "embedding", "computer-use", "robotics", "pro")


def _model_version(name):
    """モデル名から版数を取り出す（例：gemini-3.5-pro → 3.5）。取れなければ0。"""
    match = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
    return float(match.group(1)) if match else 0.0


def _newest_first_key(name):
    """版数の新しい順。同じ版なら正式版（previewなし）を先にする。軽量版（lite）は最後に回す。"""
    return ("lite" in name, -_model_version(name), "preview" in name, name)


def order_candidate_models(available_model_names, preferred=None, first=None):
    """このキーで使えるモデル一覧から、試す順番の候補リストを作る。

    preferred を指定すると、その順を優先し残りを新しい順に足す（検索用）。指定しなければすべて新しい順。
    available_model_names が空（一覧を取得できなかった）なら控えの表をそのまま使う。
    first を指定すると、それを先頭にする（手動でモデルを選んだ場合）。
    """
    names = [str(name).split("/")[-1] for name in (available_model_names or [])]
    if names:
        ordered = [model for model in (preferred or ()) if model in names]
        ordered += sorted(
            {
                name
                for name in names
                if "flash" in name
                and name not in ordered
                and name not in RETIRED_GEMINI_MODELS
                and not any(word in name for word in _EXCLUDED_MODEL_WORDS)
            },
            key=_newest_first_key,
        )
    else:
        ordered = list(preferred or PREFERRED_GEMINI_MODELS)
    if first:
        ordered = [first] + [model for model in ordered if model != first]
    return ordered


def should_try_next_model(error):
    """このエラーなら別のモデルで再試行する価値があるか（モデル不在・利用不可・上限超過・混雑）。

    混雑（503など）はモデルごとに起きるため次へ進む。通信切れはどのモデルでも同じなので進まない。
    """
    signature = f"{type(error).__name__} {error}".lower()
    if "api key not valid" in signature or "api_key_invalid" in signature:
        return False
    if getattr(error, "code", None) in (500, 502, 503, 504):
        return True
    if any(marker in signature for marker in ("404", "not found", "notfound", "is not supported", "not available", "invalidargument", "invalid_argument", "400", "failed_precondition", "403", "permission")):
        return True
    if any(marker in signature for marker in ("429", "resource_exhausted", "resourceexhausted", "quota", "rate limit")):
        return True
    return False


_SECRET_PATTERN = re.compile(r"(key=|api[_-]?key[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9_\-]{8,}", re.IGNORECASE)


def summarize_gemini_error_detail(error, limit=180):
    """画面に出すエラーの詳細（HTTPコードと短い説明）。APIキーらしき文字列は伏せる。"""
    code = getattr(error, "code", None)
    status = getattr(error, "status", None)
    message = getattr(error, "message", None) or str(error)
    text = " ".join(str(part) for part in (code, status, message) if part)
    text = _SECRET_PATTERN.sub(r"\1***", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def build_thinking_settings(model):
    """Flash系モデルの「考える量」を抑える設定（ThinkingConfigの引数）。対象外は None。

    Gemini 3系以降のFlashは初期設定でじっくり考えるため、長い入力だと1分以上かかることがある。
    カルテ・計画書の下書きには深い推論は不要なので、速さを優先して控えめにする。
    Pro系（有料キーで選ぶ高性能モデル）は品質を優先して初期設定のままにする。
    """
    name = str(model).lower()
    if "flash" not in name or "-pro" in name:
        return None
    if "flash-lite" in name and name.startswith("gemini-2"):
        return None  # 2.5 Flash-Liteは初期設定で考えない
    if name.startswith("gemini-2.5-flash"):
        return {"thinking_budget": 512}  # 2.5系は上限トークン数で指定
    if re.match(r"gemini-([3-9]|\d{2})", name):
        return {"thinking_level": "LOW"}  # 3系以降は段階で指定
    return None


def _config_with_thinking(base_config, thinking):
    """元の設定（検索ツールなど）を残したまま、考える量の設定を加えたコピーを返す。"""
    from google.genai import types as genai_types

    config = base_config.model_copy() if base_config is not None else genai_types.GenerateContentConfig()
    config.thinking_config = genai_types.ThinkingConfig(**thinking)
    return config


def generate_with_fallback(client, models, contents, config=None, fast=True):
    """候補モデルを順に試し、(レスポンス, 使ったモデル, 失敗の記録) を返す。

    fast=True ならFlash系の考える量を抑えて速く返す。その設定が使えないモデルでは設定なしで1回やり直す。
    すべて失敗したら最後のエラーを投げる。失敗の記録は [(モデル名, エラー詳細), ...]。
    """
    failures = []
    last_error = None
    for model in models:
        thinking = build_thinking_settings(model) if fast else None
        attempts = [_config_with_thinking(config, thinking), config] if thinking else [config]
        for attempt_index, attempt_config in enumerate(attempts):
            started = time.monotonic()
            try:
                kwargs = {"model": model, "contents": contents}
                if attempt_config is not None:
                    kwargs["config"] = attempt_config
                return client.models.generate_content(**kwargs), model, failures
            except Exception as error:  # モデルごとの失敗を記録して次へ
                last_error = error
                elapsed = time.monotonic() - started
                failures.append((model, f"{summarize_gemini_error_detail(error)}（{elapsed:.0f}秒）"))
                # 考える量の設定が原因らしい400なら、同じモデルを設定なしでもう一度試す
                if attempt_index == 0 and len(attempts) > 1 and "thinking" in str(error).lower():
                    continue
                break
        if not should_try_next_model(last_error):
            break
    if last_error is None:
        raise RuntimeError("試せるGeminiモデルがありません。")
    last_error.model_failures = failures
    raise last_error


def list_generate_models(client):
    """このAPIキーで generateContent が使えるモデル名の一覧。取得できなければ空リスト。"""
    try:
        names = []
        for model in client.models.list():
            actions = getattr(model, "supported_actions", None) or []
            if actions and "generateContent" not in actions:
                continue
            name = getattr(model, "name", "")
            if name:
                names.append(name.split("/")[-1])
        return names
    except Exception:
        return []


# --- 有料キー向け：Pro系（高性能）モデルを優先する ---
# 有料キーではPro系を新しい順に試し、使えなければFlash系へ自動で下がる。
# gemini-4-argon は料金が上がるため自動では選ばない（使う場合は「モデルを指定する」に入力）。
# 下の表は一覧を取得できなかったときの控え。
PREFERRED_PRO_MODELS = (
    "gemini-3.1-pro-preview",
    "gemini-2.5-pro",
)
_PRO_EXCLUDED_WORDS = (
    "image", "tts", "live", "audio", "embedding", "computer-use", "robotics", "customtools",
)


def order_paid_candidate_models(available_model_names, first=None):
    """有料キー用の候補：Pro系（新しい順）→ 無料キー用のFlash系の順。"""
    names = [str(name).split("/")[-1] for name in (available_model_names or [])]
    if names:
        pro = sorted(
            {
                name
                for name in names
                if "-pro" in name and not any(word in name for word in _PRO_EXCLUDED_WORDS)
            },
            key=_newest_first_key,
        )
    else:
        pro = list(PREFERRED_PRO_MODELS)
    ordered = pro + [model for model in order_candidate_models(names) if model not in pro]
    if first:
        ordered = [first] + [model for model in ordered if model != first]
    return ordered


# --- 入力内容のバックアップ（書き出し・読み込み） ---
# エラーで生成できなかったときに入力をやり直さなくて済むよう、画面の入力内容をテキストファイルに保存し、
# あとでサイドバーから読み込めるようにする。中身は先頭の注意書き（#で始まる行）＋JSON。
INPUT_BACKUP_FORMAT = "pt-eval-input-backup"
INPUT_BACKUP_FORMAT_VERSION = 1
# 書き出さない（読み込みでも上書きしない）キー：確認チェック、ボタン、結果、設定など
_BACKUP_EXCLUDED_KEYS = {"generation_result", "pending_auto_download", "auto_download_enabled", "backup_uploader", "backup_load_message"}
_BACKUP_EXCLUDED_PREFIXES = ("privacy", "dates_confirmed", "btn_", "download_", "copy_paste_", "FormSubmitter", "_")
_BACKUP_MAX_TEXT_LENGTH = 20000


def is_backup_target_key(key):
    """入力のバックアップ対象にするsession_stateのキーか。"""
    key = str(key)
    return key not in _BACKUP_EXCLUDED_KEYS and not key.startswith(_BACKUP_EXCLUDED_PREFIXES)


def _encode_backup_value(value):
    """JSONにできる形へ変換する。対象外の型は None を返す（書き出さない）。"""
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return {"v": value}
    if isinstance(value, str):
        return {"v": value[:_BACKUP_MAX_TEXT_LENGTH]}
    if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
        return {"date": value.isoformat()}
    if isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
        return {"list": list(value)}
    return None


def _decode_backup_value(encoded):
    """_encode_backup_value の逆変換。形式が正しくなければ ValueError。"""
    if not isinstance(encoded, dict) or len(encoded) != 1:
        raise ValueError("値の形式が正しくありません。")
    kind, value = next(iter(encoded.items()))
    if kind == "v" and (value is None or isinstance(value, (bool, int, float, str))):
        return value
    if kind == "date" and isinstance(value, str):
        return datetime.date.fromisoformat(value)
    if kind == "list" and isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value
    raise ValueError("値の形式が正しくありません。")


def build_input_backup_text(state, app_version, exported_at):
    """session_stateの入力内容をバックアップ用テキストにする。"""
    values = {}
    for key in sorted(str(key) for key in state.keys()):
        if not is_backup_target_key(key):
            continue
        encoded = _encode_backup_value(state[key])
        if encoded is not None:
            values[key] = encoded
    payload = {
        "format": INPUT_BACKUP_FORMAT,
        "format_version": INPUT_BACKUP_FORMAT_VERSION,
        "app_version": app_version,
        "exported_at": exported_at.strftime("%Y-%m-%d %H:%M"),
        "values": values,
    }
    header = (
        "# 理学療法評価AIアシスタント 入力内容バックアップ\n"
        f"# 作成日時：{payload['exported_at']}（アプリ v{app_version}）\n"
        "# 読み込み方法：アプリのサイドバー「保存した入力内容を読み込む」からこのファイルを選んでください。\n"
        "# ※患者さんの評価内容が含まれます。院内のPCにだけ保存し、使い終わったら削除してください。\n"
        "# ※この下の行は編集しないでください（読み込めなくなります）。\n"
    )
    return header + json.dumps(payload, ensure_ascii=False, indent=1)


def parse_input_backup_text(text):
    """バックアップ用テキストを読み、(入力内容のdict, アプリ版) を返す。読めなければ ValueError（日本語）。"""
    body = "\n".join(line for line in str(text).splitlines() if not line.lstrip().startswith("#"))
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as error:
        raise ValueError("ファイルの中身を読み取れませんでした。このアプリで保存したファイルか確認してください。") from error
    if not isinstance(payload, dict) or payload.get("format") != INPUT_BACKUP_FORMAT:
        raise ValueError("このアプリの入力バックアップファイルではありません。")
    if payload.get("format_version") != INPUT_BACKUP_FORMAT_VERSION:
        raise ValueError("対応していない形式のバックアップファイルです。アプリを最新にしてからお試しください。")
    raw_values = payload.get("values")
    if not isinstance(raw_values, dict):
        raise ValueError("入力内容が見つかりませんでした。")
    values = {}
    for key, encoded in raw_values.items():
        if not isinstance(key, str) or not is_backup_target_key(key):
            continue  # 確認チェックやボタンなどは読み込まない
        try:
            values[key] = _decode_backup_value(encoded)
        except ValueError:
            continue  # 壊れた項目だけ飛ばす
    return values, str(payload.get("app_version", ""))


def build_input_backup_file_name(joint, exported_at):
    """バックアップのファイル名（患者情報を含めない）。"""
    return f"入力バックアップ_{joint}_{exported_at.strftime('%Y%m%d_%H%M')}.txt"


def build_reset_value(current_value, today):
    """リセット時の値（初期値がわからない入力欄用）。型に合わせて空の値にする。"""
    if isinstance(current_value, bool):
        return False
    if isinstance(current_value, str):
        return ""
    if isinstance(current_value, (list, tuple)):
        return []
    if isinstance(current_value, datetime.date) and not isinstance(current_value, datetime.datetime):
        return today
    return None
