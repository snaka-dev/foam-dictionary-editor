# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026 Shinji NAKAGAWA
LANGUAGE_NAME = "日本語"

TRANSLATIONS: dict[str, str] = {
    # ── window / app ──────────────────────────────────────────────────────────
    "foam dictionary editor": "foam ディクショナリエディタ",
    "Language": "言語",
    "Language Changed": "言語の変更",
    "The language will change after restarting the application.": "アプリケーションを再起動すると言語が変わります。",
    "Appearance": "外観",
    "Appearance Changed": "外観の変更",
    "Follow System": "システムに従う",
    "Light": "ライト",
    "Dark": "ダーク",
    "The theme will change after restarting the application.": "アプリケーションを再起動するとテーマが変わります。",
    "UI Scale": "UI の拡大率",
    "UI Scale Changed": "UI 拡大率の変更",
    "The interface scale will change after restarting the application.": "アプリケーションを再起動すると UI の拡大率が変わります。",

    # ── menus ─────────────────────────────────────────────────────────────────
    "Case": "ケース",
    # "Open Case" (no ellipsis) stays too: keyboard_shortcuts_dialog.py's
    # _SECTIONS_DATA reaches tr() with the bare action name, without the
    # ellipsis the menu/toolbar label carries.
    "Open Case": "ケースを開く",
    "Open Case…": "ケースを開く…",
    "Open from Case Library…": "ケースライブラリから開く…",
    "Reload Case": "ケースを再読み込み",
    "Save Case": "ケースを保存",
    "Save as New Case…": "新しいケースとして保存…",
    "Duplicate Case…": "ケースを複製…",
    "Duplicate from Case Library…": "ケースライブラリから複製…",
    "Clean Backup Files…": "バックアップファイルを削除…",
    "Compare with Case…": "ケースと比較…",
    "Exit": "終了",
    "Settings": "設定",
    "Set Default Case Directory…": "デフォルトケースディレクトリの設定…",
    "Manage Case Library…": "ケースライブラリの管理…",
    "Manage Extra Files & Directories…": "追加ファイル＆ディレクトリの管理…",
    "Reset File List": "ファイルリストをリセット",
    "{name} in this case could not be read, so its extra files are not "
    "listed. It will be kept as {name}.bad when the list is next changed.":
        "このケースの {name} を読み込めなかったため、追加ファイルは表示されていません。"
        "次にリストを変更したとき、{name}.bad として残されます。",
    "Manage Schema Modules…": "スキーマモジュールの管理…",
    "Reset Window Size": "ウィンドウサイズをリセット",
    "Restore Last Session on Startup": "起動時に前回のセッションを復元",
    "Reopen the window layout, case and files from the last time the "
    "application was closed. Unticking this keeps what is stored; use "
    "Forget Saved Session to discard it.":
        "前回アプリケーションを終了したときのウィンドウレイアウト・ケース・ファイルを復元します。"
        "チェックを外しても保存されている内容は残ります。破棄するには Forget Saved Session を使用してください。",
    "Forget Saved Session": "保存されたセッションを破棄",
    "Discard the stored window layouts, including those of the other "
    "variants. The next launch opens a default window.":
        "保存されているウィンドウレイアウトを、他のバリアントのものも含めて破棄します。"
        "次回起動時はデフォルトのウィンドウで開きます。",
    "Saved session discarded.": "保存されたセッションを破棄しました。",
    "Session restored, except: {details}": "セッションを復元しました（次を除く）: {details}",
    "Reset All Settings…": "すべての設定をリセット…",
    "View": "表示",
    "Show Type Column": "型列を表示",
    "BlockMesh 3-D Panel": "BlockMesh 3Dパネル",
    "BlockMesh 3-D Panel  (unavailable: xterm active)": "BlockMesh 3Dパネル（利用不可: xterm使用中）",
    "Tools": "ツール",
    "Launch foamMonitor to plot residuals or other data with gnuplot":
        "foamMonitor を起動し、残差などのデータを gnuplot でプロットします",
    "Restore 0/ from 0.orig": "0/ を 0.orig から復元",
    "Delete 0/ and replace it with a fresh copy of 0.orig/":
        "0/ を削除し、0.orig/ の新しいコピーで置き換えます",
    "Run blockMesh…": "blockMesh を実行…",
    "Choose options and run blockMesh in the terminal panel":
        "オプションを選択して blockMesh をターミナルパネルで実行します",
    "Run snappyHexMesh…": "snappyHexMesh を実行…",
    "Choose options and run snappyHexMesh in the terminal panel":
        "オプションを選択して snappyHexMesh をターミナルパネルで実行します",
    "Run topoSet…": "topoSet を実行…",
    "Choose options and run topoSet in the terminal panel":
        "オプションを選択して topoSet をターミナルパネルで実行します",
    "Run setFields…": "setFields を実行…",
    "Choose options and run setFields in the terminal panel — sets "
    "initial field regions in 0/ from system/setFieldsDict":
        "オプションを選択して setFields をターミナルパネルで実行します — "
        "system/setFieldsDict に従って 0/ の初期場の領域を設定します",
    "Run checkMesh…": "checkMesh を実行…",
    "Choose options and run checkMesh in the terminal panel to "
    "validate the mesh":
        "オプションを選択して checkMesh をターミナルパネルで実行し、"
        "メッシュを検証します",
    "Open Mesh in ParaView…": "メッシュを ParaView で開く…",
    "Open the case's generated mesh in ParaView (paraFoam)":
        "ケースの生成済みメッシュを ParaView (paraFoam) で開きます",
    "View Log Summary…": "ログ要約を表示…",
    "Show a condensed summary of a log.* file (blockMesh, snappyHexMesh, topoSet, setFields, checkMesh, ...)":
        "log.* ファイル (blockMesh, snappyHexMesh, topoSet, setFields, checkMesh, ...) の要約を表示します",
    "Help": "ヘルプ",
    # About/Keyboard Shortcuts/Resources dropped their ellipsis (Phase 4: they
    # only display information, never ask for anything) and now read exactly
    # like the matching dialogs' setWindowTitle() calls further down this
    # file, so no new entry is needed here -- a second one would duplicate
    # the key and fail test_ja_translations_has_no_duplicate_keys.

    # ── top bar buttons / labels ──────────────────────────────────────────────
    "Save File": "ファイルを保存",
    "Case:": "ケース:",
    "File:": "ファイル:",
    "Current case name": "現在のケース名",
    "Current file name": "現在のファイル名",
    "No case opened": "ケースが開かれていません",
    "No file loaded": "ファイルが読み込まれていません",

    # ── editor panel: find toolbar ────────────────────────────────────────────
    # "Find", "Find Next" and "Find in Tree" are already covered above (Help >
    # Keyboard Shortcuts uses the same English strings for its row labels).
    # "Find Prev" is deliberately a separate key from "Find Previous": the
    # toolbar button is width-sensitive and shortens the word, while the
    # shortcuts dialog spells it out in full.
    "Find Prev": "前を検索",
    "Find text (Ctrl+F)": "テキストを検索します (Ctrl+F)",
    "Find previous occurrence (Shift+F3)": "前の一致を検索します (Shift+F3)",
    "Find next occurrence (F3)": "次の一致を検索します (F3)",
    "Select the tree entry for the current cursor line (Ctrl+Shift+T)":
        "現在のカーソル行に対応するツリー項目を選択します (Ctrl+Shift+T)",
    "Highlight": "ハイライト",
    "Toggle syntax highlighting": "構文ハイライトの表示を切り替えます",
    "Line: {n}": "行: {n}",
    "Text to find:": "検索するテキスト:",
    "Text not found: {text}": "見つかりませんでした: {text}",

    # ── editor↔tree sync bar (bottom tab bar corner) ──────────────────────────
    "Apply Text to Tree": "テキストをツリーに適用",
    "Reload from Tree": "ツリーから再読み込み",
    "Re-parse the editor text and rebuild the tree above":
        "エディタのテキストを解析し直して上のツリーを再構築します",
    "Regenerate the editor text from the tree above":
        "上のツリーからエディタのテキストを生成し直します",
    "Minimize the editor pane to its tab bar": "エディタペインをタブバーまで最小化",
    "Restore the editor pane": "エディタペインを元に戻す",

    # ── View menu: pane minimize ──────────────────────────────────────────────
    "File List": "ファイル一覧",
    "Detail Pane": "詳細ペイン",
    "Editor / Terminal Pane": "Editor / Terminal ペイン",
    "Editor Pane": "Editor ペイン",
    "Panes (show / minimize)": "ペイン（表示 / 最小化）",
    "Minimize a pane": "ペインを最小化",

    # ── tree area ─────────────────────────────────────────────────────────────
    "Filter keys…": "キーをフィルタ…",
    "Auto-scroll editor": "エディタ自動スクロール",
    "Auto-scroll editor (stale)": "エディタ自動スクロール（古い情報）",
    "When checked, the editor scrolls to the selected tree entry.\n"
    "The span highlight is always shown regardless of this setting.":
        "チェックすると、選択したツリーエントリへエディタがスクロールします。\n"
        "スパンハイライトはこの設定に関係なく常に表示されます。",
    "Source lines are stale — the editor text has changed since the last parse.\n"
    "Apply Text to Tree to re-enable jump-to-line and span highlight.":
        "ソース行が古くなっています — 最後の解析以降にエディタのテキストが変更されました。\n"
        "「テキストをツリーに適用」を実行して行ジャンプとスパンハイライトを再有効にしてください。",

    # ── tab labels ────────────────────────────────────────────────────────────
    "Editor": "エディタ",
    "Tree": "ツリー",
    "Boundary": "境界",
    "BlockMesh": "BlockMesh",
    "Extra Files": "追加ファイル",
    "Extra Directories": "追加ディレクトリ",
    "My Links": "マイリンク",
    "OpenFOAM": "OpenFOAM",

    # ── diff bar ──────────────────────────────────────────────────────────────
    "Side by side": "並べて表示",
    "Show BlockMesh 3-D view alongside the tree (side-by-side)":
        "BlockMesh 3D ビューをツリーの横に並べて表示します",
    "Clear": "クリア",
    "Select Reference Case Directory": "参照ケースディレクトリを選択",
    "Comparing with: <b>{name}</b>": "<b>{name}</b> と比較中",
    "Diff cleared.": "差分をクリアしました。",
    "Diff: {rel} not found in reference case.": "差分: {rel} が参照ケースに見つかりません。",
    "Diff: {n} difference{s} in {rel}.": "差分: {rel} に {n} 件{s}の差異。",
    "Diff: could not parse {rel} in the reference case.":
        "差分: 参照ケースの {rel} を解析できませんでした。",
    "Diff: {n} reference file(s) could not be parsed and were skipped.":
        "差分: 参照ケースの {n} 個のファイルを解析できずスキップしました。",

    # ── comparison tree panel (diff reference tree) ───────────────────────────
    "Reference case": "参照ケース",
    "Reference: {case}": "参照: {case}",
    "Use this value": "この値を使用",

    # ── terminal panel ────────────────────────────────────────────────────────
    "Terminal": "ターミナル",
    "xterm terminal  (hides BlockMesh 3-D panel)": "xterm ターミナル （BlockMesh 3Dパネルを隠します）",
    "Not available: QtWebEngine / PTY not installed": "利用不可: QtWebEngine / PTY がインストールされていません",

    # ── BlockMesh 3-D panel ────────────────────────────────────────────────────
    # Dictionary/tool proper nouns (topoSet, snappyHexMesh, setFields, sample,
    # STL) keep their spelling in Japanese, same convention as "BlockMesh"
    # above and "blockMesh" embedded in the Tools-menu strings.
    "pyvista / pyvistaqt is not installed.\nRun:  pip install pyvista pyvistaqt":
        "pyvista / pyvistaqt がインストールされていません。\n次を実行してください:  pip install pyvista pyvistaqt",
    'The 3-D view could not start: {error}':
        '3D ビューを起動できませんでした: {error}',
    "Mouse:  drag = rotate  |  Shift+drag = pan  |  scroll / right-drag = zoom  |  R = reset camera  |  F = fly to point":
        "マウス:  ドラッグ = 回転  |  Shift+ドラッグ = パン  |  "
        "スクロール / 右ドラッグ = ズーム  |  R = カメラをリセット  |  F = ポイントへ移動",
    "Rotate:        Left drag\nPan:           Shift + left drag\nZoom:          Scroll wheel  or  right drag\nReset camera:  R\nFly to point:  F":
        "回転:              左ドラッグ\nパン:              Shift + 左ドラッグ\n"
        "ズーム:            スクロールホイール  または  右ドラッグ\n"
        "カメラをリセット:    R\nポイントへ移動:      F",
    "Preview mode — changes shown in 3-D view only. Tree and file are not modified. Click Refresh to reset.":
        "プレビューモード — 変更は3Dビューにのみ反映されます。"
        "ツリーとファイルは変更されません。リセットするには更新をクリックしてください。",
    "Refresh": "更新",
    "View:": "表示:",
    "Vertices": "頂点",
    "Vertex labels": "頂点ラベル",
    "Vertices table": "頂点テーブル",
    "Blocks": "ブロック",
    "Block edges": "ブロックの辺",
    "Block labels": "ブロックラベル",
    "Color blocks": "ブロックに色付け",
    "Solid blocks": "ブロックを塗りつぶし",
    "Boundary faces": "境界面",
    "topoSet": "topoSet",
    "Show topoSet geometry": "topoSet の形状を表示",
    "Action colours": "アクションの色",
    "Show geometry sources from topoSetDict, or toggle individual shapes\n(load topoSetDict to populate)":
        "topoSetDict の形状ソースを表示、または個々の形状の表示を切り替えます\n"
        "（topoSetDict を読み込むと表示されます）",
    "snappyHexMesh": "snappyHexMesh",
    "Show snappyHexMesh geometry": "snappyHexMesh の形状を表示",
    "Category colours": "カテゴリの色",
    "Show geometry/refinementSurfaces/refinementRegions from\nsnappyHexMeshDict, or toggle individual shapes\n(load snappyHexMeshDict to populate)":
        "snappyHexMeshDict の geometry/refinementSurfaces/refinementRegions を"
        "表示、\nまたは個々の形状の表示を切り替えます\n"
        "（snappyHexMeshDict を読み込むと表示されます）",
    "setFields": "setFields",
    "Show setFields regions": "setFields の領域を表示",
    "Region colour": "領域の色",
    "Show region sources from setFieldsDict, or toggle individual shapes\n(load setFieldsDict to populate). Regions larger than the block mesh\nare clipped in the view and marked '(clipped)'.":
        "setFieldsDict の領域ソースを表示、または個々の形状の表示を切り替えます\n"
        "（setFieldsDict を読み込むと表示されます）。ブロックメッシュより大きい\n"
        "領域はビュー内でクリップされ '(clipped)' と表示されます。",
    "sample": "sample",
    "Show sampling geometry": "サンプリング形状を表示",
    "Sampling colour": "サンプリングの色",
    "probes / lines / planes": "プローブ / ライン / 平面",
    "Show sampling geometry — probes, sample lines, sample planes — from\ncontrolDict's functions {} block or a standalone sampling dict\n(sample / probes / surfaces / singleGraph), or toggle individual\nshapes (load one of those files to populate)":
        "サンプリング形状 — プローブ、サンプルライン、サンプル平面 — を\n"
        "controlDict の functions {} ブロックまたは単独のサンプリング"
        "ディクショナリ\n（sample / probes / surfaces / singleGraph）から表示、"
        "または個々の\n形状の表示を切り替えます"
        "（いずれかのファイルを読み込むと表示されます）",
    "STL": "STL",
    "Load STL / OBJ…": "STL / OBJ を読み込み…",
    "Load STL / OBJ": "STL / OBJ を読み込み",
    "STL / OBJ files": "STL / OBJ ファイル",
    "Unload": "解除",
    "Clear STL": "STL をクリア",
    "Export Shapes as STL…": "形状を STL としてエクスポート…",
    "Save topoSetDict / snappyHexMeshDict / setFieldsDict shapes as\nindividual STL files (load one of those dicts to populate)":
        "topoSetDict / snappyHexMeshDict / setFieldsDict の形状を個別の\n"
        "STL ファイルとして保存します（いずれかのディクショナリを読み込むと"
        "表示されます）",
    "Show loaded surfaces": "読み込んだサーフェスを表示",
    "Load STL/OBJ surfaces as a reference overlay, toggle or unload\nindividual ones, or export dictionary shapes as STL files":
        "STL/OBJ サーフェスを参照オーバーレイとして読み込み、個々の表示切替や\n"
        "解除を行うか、ディクショナリの形状を STL ファイルとしてエクスポートします",
    "STL Load Error": "STL 読み込みエラー",
    "Could not load:\n{files}": "読み込めませんでした:\n{files}",
    "Save Image…": "画像を保存…",
    "Save the 3-D view as an image file, exactly as shown":
        "3D ビューを表示されているそのままの状態で画像ファイルに保存します",
    # Also the Help > Keyboard Shortcuts row label, which uses the same
    # English string as the file dialog's title (cf. "Find in Tree" above).
    "Save 3-D View as Image": "3D ビューを画像として保存",
    # The format names sit before the "(" because Qt's gtk3 helper builds a
    # native GTK filter label from that part alone and drops the patterns.
    "Image files - PNG, JPEG, BMP, TIFF": "画像ファイル - PNG, JPEG, BMP, TIFF",
    "Overwrite File?": "ファイルを上書きしますか?",
    "{path} already exists.\nReplace it?": "{path} は既に存在します。\n置き換えますか?",
    "Save Image Error": "画像の保存エラー",
    "Could not save the image:\n{error}": "画像を保存できませんでした:\n{error}",
    "Saved 3-D view to {path}": "3D ビューを {path} に保存しました",
    "Show all {noun}": "すべての{noun}を表示",
    "Hide all {noun}": "すべての{noun}を非表示",
    "shapes": "図形",
    "surfaces": "サーフェス",
    "Non-geometric sources ({n})": "非形状ソース ({n})",
    "(unnamed)": "（無名）",
    "(no geometry)": "（形状なし）",
    "(no fieldValues)": "（fieldValues なし）",
    "Axes": "軸",
    "Grid": "グリッド",
    "Swap X and Y": "X と Y を入れ替え",
    "Draw each column along x and its time or position along y, e.g. y against Ux": "各列を横軸に、時刻や位置を縦軸に描きます（例: Ux に対する y）",
    "Dimensions": "寸法",
    "Scale": "スケール",
    "Label size:": "ラベルサイズ:",
    "Font size for vertex and block labels": "頂点ラベルとブロックラベルのフォントサイズ",
    "Preview": "プレビュー",
    "Enable Preview mode: edit vertex coordinates in the table.\nChanges are shown in the 3-D view only — tree and file are not modified.\nClick Refresh to reset to the tree values.":
        "プレビューモードを有効にし、テーブルで頂点座標を編集します。\n"
        "変更は3Dビューにのみ反映されます — ツリーとファイルは変更されません。\n"
        "ツリーの値に戻すには更新をクリックしてください。",
    "⚙ Variable-based": "⚙ 変数ベース",
    "… {n} vertices total (table limited to {shown})":
        "… 全 {n} 頂点（テーブルは {shown} 件まで表示）",

    # ── status bar ────────────────────────────────────────────────────────────
    "Tree changes applied to text editor": "ツリーの変更をテキストエディタに適用しました",
    "Text typed in the editor was not applied to the tree, and this tree edit replaced it. Undo in the tree (Ctrl+Z) brings it back.": "エディタに入力したテキストはツリーに適用されておらず、今回のツリー編集で置き換えられました。ツリーで元に戻す（Ctrl+Z）と復元できます。",
    "No unsaved files.": "未保存のファイルはありません。",
    "File list reset to default.": "ファイルリストをデフォルトにリセットしました。",
    "Could not delete {name}. The file list is unchanged.":
        "{name} を削除できませんでした。ファイル一覧は変更されていません。",
    "No extra files configured for this case.": "このケースには追加ファイルが設定されていません。",
    "Paste failed: value format not accepted": "貼り付け失敗: 値の形式が受け付けられません",
    "Copied: {text}": "コピーしました: {text}",
    "Apply Text to Tree to enable editor-to-tree sync": "「テキストをツリーに適用」でエディタとツリーの同期を有効にしてください",
    "No tree entry found for line {line}": "行 {line} に対応するツリーエントリが見つかりません",
    "Entry is hidden by the current filter": "エントリが現在のフィルタで非表示になっています",
    "Apply Text to Tree to re-enable jump-to-line": "「テキストをツリーに適用」で行ジャンプを再有効にしてください",
    "This entry has no place in the text": "このエントリはテキスト上に対応する位置がありません",
    "Cannot apply: '{path}' is not a dictionary in the current case":
        "適用できません: '{path}' は現在のケースでは辞書ではありません",
    "'{key}' is already present in the current case": "'{key}' は現在のケースに既に存在します",
    "Applied '{key}' from reference case": "参照ケースから '{key}' を適用しました",
    "Inserted '{key}' from reference case": "参照ケースから '{key}' を挿入しました",
    "Case reloaded: {path}": "ケースを再読み込みしました: {path}",
    "Duplicated to: {dest}": "複製しました: {dest}",
    "Saved as new case: {dest}": "新しいケースとして保存しました: {dest}",
    "Loaded: {path}": "読み込みました: {path}",
    # Singular and plural are separate keys on purpose: an interpolated noun
    # never passes through tr(), so a shared "{entries}" key would splice the
    # English word into the Japanese sentence. Japanese has no plural, so both
    # keys map to the same wording here.
    "Parsed: {path} — 1 unrecognized entry": "解析しました: {path} — 1 件の未認識エントリ",
    "Parsed: {path} — {n} unrecognized entries": "解析しました: {path} — {n} 件の未認識エントリ",
    "Parsed successfully: {path}": "正常に解析しました: {path}",
    "Parse warning: {e}": "解析時の警告: {e}",
    "Script file — text editing only: {path}": "スクリプトファイル — テキスト編集のみ: {path}",
    "Script file — tree editing unavailable": "スクリプトファイルのためツリー編集は利用できません",
    "Text file — no dictionary tree: {path}": "テキストファイル — 辞書ツリーはありません: {path}",
    "Text file — tree editing unavailable": "テキストファイルのためツリー編集は利用できません",
    "case root": "ケースルート",

    # ── included files (#include resolution) ──────────────────────────────────
    "included files": "インクルードファイル",
    "included from {origin}": "インクルード元: {origin}",
    "read-only": "読み取り専用",
    "read-only — outside the case directory": "読み取り専用 — ケースディレクトリの外",
    "Read-only file — outside the case directory: {name}": "読み取り専用ファイル — ケースディレクトリの外: {name}",
    "Read-only file — tree editing unavailable": "読み取り専用ファイルのためツリー編集は利用できません",
    "Open Included File": "インクルードファイルを開く",
    "resolves to {path}": "解決先: {path}",
    "Include not found: {target}": "インクルードが見つかりません: {target}",
    "Optional include not present: {target}": "省略可能なインクルードは存在しません: {target}",
    "No OpenFOAM installation found — #includeEtc/#includeFunc cannot be resolved.": "OpenFOAM のインストールが見つかりません — #includeEtc/#includeFunc は解決できません。",
    "Copy into case...": "ケースにコピー...",
    "Copy into Case": "ケースにコピー",
    "Copy {name} into the case as:": "{name} をケース内に次の名前でコピー:",
    "Copied into case: {name}": "ケースにコピーしました: {name}",
    "Destination must be inside the case directory.": "コピー先はケースディレクトリ内である必要があります。",
    "Copy Error": "コピーエラー",
    "Could not copy file:\n{e}": "ファイルをコピーできませんでした:\n{e}",

    "Saved: {path}": "保存しました: {path}",
    "Saved: {path} — 1 unrecognized entry": "保存しました: {path} — 1 件の未認識エントリ",
    "Saved: {path} — {n} unrecognized entries": "保存しました: {path} — {n} 件の未認識エントリ",
    "Saved and parsed: {path}": "保存して解析しました: {path}",
    "Saved, but parse failed: {e}": "保存しましたが、解析に失敗しました: {e}",
    "Saved {n} file(s).": "{n} 件のファイルを保存しました。",
    "Added {n} file(s) to the file list.": "{n} 件のファイルをファイルリストに追加しました。",
    "File name must not be empty.": "ファイル名を入力してください。",
    "File name must not contain path separators.": "ファイル名にパス区切り文字を含めないでください。",
    "File already exists: {name}": "ファイルが既に存在します: {name}",
    "Created: {name}": "作成しました: {name}",
    "Backup created: {rel}{suffix}": "バックアップを作成しました: {rel}{suffix}",
    " (includes unsaved edits)": " (未保存の編集を含む)",
    "Removed from extra files: {name}": "追加ファイルから削除しました: {name}",
    "Added directory: {dir}/": "ディレクトリを追加しました: {dir}/",
    "Removed directory from file list: {dir}/": "ファイルリストからディレクトリを削除しました: {dir}/",
    "Deleted: {name}": "削除しました: {name}",
    "Duplicated: {src} → {dst}": "複製しました: {src} → {dst}",
    "Deleted {n} backup file(s).": "{n} 件のバックアップファイルを削除しました。",
    "Boundary updated: {file} / {patch}": "境界を更新しました: {file} / {patch}",
    "Created boundary: {field} / {patch}": "境界を作成しました: {field} / {patch}",
    "Pasted to {file} / {patch}": "{file} / {patch} に貼り付けました",
    "Deleted boundary: {file} / {patch}": "境界を削除しました: {file} / {patch}",
    "Renamed '{old}' → '{new}' in {n} file(s).": "'{old}' を '{new}' に {n} 件のファイルでリネームしました。",
    "Deleted BoundaryField '{patch}' from {n} file(s).": "'{patch}' を {n} 件のファイルから削除しました。",
    "Added BoundaryField '{patch}' to {n} file(s). Edit each cell to add boundary condition content.":
        "'{patch}' を {n} 件のファイルに追加しました。各セルを編集して境界条件の内容を追加してください。",

    # ── QMessageBox titles ────────────────────────────────────────────────────
    "Unsaved Changes": "未保存の変更",
    "No Case Open": "ケースが開かれていません",
    "Destination Already Exists": "保存先が既に存在します",
    "Duplicate Error": "複製エラー",
    "Save As Error": "名前を付けて保存エラー",
    "Duplicate Complete": "複製完了",
    "Possibly Not an OpenFOAM Case": "OpenFOAMケースではない可能性があります",
    "Directory Saved": "ディレクトリを保存しました",
    "Size Reset": "サイズをリセットしました",
    "Case Library Empty": "ケースライブラリが空です",
    "Select Library": "ライブラリを選択",
    "Error": "エラー",
    "Large Non-Dictionary File": "非ディクショナリファイル（大）",
    "'{name}' does not appear to be an OpenFOAM dictionary ({size} KB).\nThe tree view will not be available.\nLoading may take a while — the application will not respond during this time.\n\nOpen anyway?":
        "'{name}' はOpenFOAMのディクショナリではない可能性があります（{size} KB）。\nツリービューは利用できません。\n読み込みに時間がかかる場合があります — この間、アプリケーションは応答しなくなります。\n\n開きますか？",
    "Loading large file: {name} — please wait…":
        "大きいファイルを読み込み中: {name} — しばらくお待ちください…",
    "Parse Warning": "解析警告",
    "Saved with Parse Warning": "解析警告付きで保存",
    "Save Error": "保存エラー",
    "Save All - Partial Failure": "すべて保存 - 部分的な失敗",
    "New File": "新しいファイル",
    "Duplicate File": "ファイルを複製",
    "Backup Error": "バックアップエラー",
    "Create File Error": "ファイル作成エラー",
    "Delete File": "ファイルを削除",
    "Delete Error": "削除エラー",
    "Delete Errors": "複数の削除エラー",
    "Cannot Delete": "削除できません",
    "Delete Directory": "ディレクトリを削除",
    "Duplicate Directory": "ディレクトリを複製",
    "Delete Entry": "エントリを削除",
    "Restore Failed": "復元に失敗",
    "Edit Error": "編集エラー",
    "Boundary Not Found": "境界が見つかりません",
    "Parse Error": "解析エラー",
    "Paste Error": "貼り付けエラー",
    "Delete BoundaryField": "BoundaryField を削除",
    "Add BoundaryField": "BoundaryField を追加",
    "Confirm Reset": "リセットの確認",
    "No Selection": "選択なし",
    "Reset Complete": "リセット完了",
    "Invalid File": "無効なファイル",
    "Invalid Directory": "無効なディレクトリ",
    "Already Added": "既に追加済み",
    "Missing URL": "URLが入力されていません",
    "No 0.orig/ to restore": "復元元の 0.orig/ がありません",
    "Restore 0/ from 0.orig/?": "0/ を 0.orig/ から復元しますか?",
    "ParaView not found": "ParaView が見つかりません",

    # ── QMessageBox messages ──────────────────────────────────────────────────
    "Read-only file — binary data cannot be edited as text: {name}": "読み取り専用ファイル — バイナリデータはテキストとして編集できません: {name}",
    "Binary file — read-only, its data cannot be edited as text: {path}": "バイナリファイル — 読み取り専用です。データはテキストとして編集できません: {path}",
    "Not run. This cannot be typed into the terminal safely, because it contains control characters:\n\n{what}\n\nRename the folder or file, or switch the terminal to Simple mode.": "実行しませんでした。制御文字を含むため、ターミナルに安全に入力できません:\n\n{what}\n\nフォルダまたはファイルの名前を変更するか、ターミナルを Simple モードに切り替えてください。",
    "Not run. The command writes {names}, which in this case is not an ordinary file of its own: it is a link, or leads outside the case, and the command would write through it.\n\nDelete or rename it first.": "実行しませんでした。このコマンドは {names} に書き込みますが、このケースではそれが通常のファイルではありません。リンクであるか、ケースの外を指しており、コマンドはその先に書き込むことになります。\n\n先に削除するか名前を変更してください。",
    "{label} is running in the background in {case} (pid {pid}), so this folder is not moved, renamed or deleted.\n\nWait for the run to finish, or stop it first: open the case and use Tools > Stop Background Run, or run kill -- -{pid} in a terminal.": "{label} が {case} でバックグラウンド実行中です（pid {pid}）。そのため、このフォルダの移動・名前変更・削除は行いません。\n\n実行の終了を待つか、先に停止してください。ケースを開いて Tools > Stop Background Run を使うか、ターミナルで kill -- -{pid} を実行します。",
    "Not renamed, because they are read-only: {files}. A binary field file cannot be rewritten as text; convert the case to ASCII first (writeFormat ascii, then foamFormatConvert), or the patch keeps its old name there.": "読み取り専用のため名前を変更しません: {files}。バイナリ形式のフィールドファイルはテキストとして書き直せません。先にケースを ASCII に変換してください（writeFormat ascii にして foamFormatConvert）。変換しない場合、これらのファイルではパッチが古い名前のまま残ります。",
    "{name} has unsaved changes. Discard them?": "{name} に未保存の変更があります。破棄しますか？",
    "The terminal was not moved into this case folder: its path contains control characters.": "ターミナルはこのケースフォルダに移動していません: パスに制御文字が含まれています。",
    "Text editor has unsaved changes. Discard them?": "テキストエディタに未保存の変更があります。破棄しますか？",
    "{count} files have unsaved changes:\n\n{names}\n\nDiscard them?": "{count} 個のファイルに未保存の変更があります:\n\n{names}\n\n破棄しますか？",
    "… and {count} more": "… ほか {count} 個",
    "These files already exist in {dir}:\n\n{names}\n\nReplace them?": "次のファイルは {dir} にすでに存在します:\n\n{names}\n\n置き換えますか？",
    "Please open a case first.": "最初にケースを開いてください。",
    "Reloading will discard unsaved changes in {count} file(s).\n\nReload from disk?":
        "{count} 件のファイルの未保存の変更が破棄されます。\n\nディスクから再読み込みしますか？",
    "There are unsaved changes. Save all files before duplicating?":
        "未保存の変更があります。複製前にすべてのファイルを保存しますか？",
    "This case folder already exists:\n{dest}\n\nReplacing it deletes everything in it ({count} items), permanently. Nothing of it is merged or kept.\n\nDelete it and replace it with the copy?": "このケースフォルダは既に存在します:\n{dest}\n\n置き換えると、その中身すべて（{count} 項目）が完全に削除されます。統合や保持はされません。\n\n削除してコピーで置き換えますか？",
    "more than {count}": "{count} 以上",
    "This already exists and will not be replaced:\n{dest}\n\n{reason}": "これは既に存在し、置き換えません:\n{dest}\n\n{reason}",
    "It is, or contains, your home folder, a Case Library folder or the open case, and replacing it would delete that.": "ホームフォルダ、Case Library フォルダ、または開いているケースそのものか、それらを含むフォルダであり、置き換えるとそれが削除されます。",
    "It is not an OpenFOAM case, and replacing it would delete everything in it. Choose another name, or remove the folder yourself.": "OpenFOAM ケースではなく、置き換えると中身がすべて削除されます。別の名前を選ぶか、ご自身でフォルダを削除してください。",
    "It is not a folder.": "フォルダではありません。",
    "The copy was made, but the folder it replaced could not be removed. It is at:\n{path}\n\n{e}": "コピーは作成されましたが、置き換えられたフォルダを削除できませんでした。次の場所にあります:\n{path}\n\n{e}",
    "The folder that was to be replaced could not be put back. It is at:\n{path}\n\n{e}": "置き換える予定だったフォルダを元に戻せませんでした。次の場所にあります:\n{path}\n\n{e}",
    "Could not remove existing directory:\n{e}": "既存のディレクトリを削除できませんでした:\n{e}",
    "Failed to duplicate case:\n{e}": "ケースの複製に失敗しました:\n{e}",
    "Case duplicated to:\n{dest}\n\nOpen the duplicated case now?":
        "ケースを複製しました:\n{dest}\n\n今すぐ複製したケースを開きますか？",
    "The new case was created, but these unsaved edits could not be written to it:\n{errors}":
        "新しいケースは作成されましたが、次の未保存の編集は書き込めませんでした:\n{errors}",
    "The original case stays open, with the edits still unsaved. The new case is at:\n{dest}":
        "元のケースを開いたままにし、編集は未保存のまま残しています。新しいケースの場所:\n{dest}",
    "the case folder was replaced on disk; reload the case":
        "ケースフォルダーがディスク上で置き換えられました。ケースを再読み込みしてください",
    "Not written — the case folder was replaced on disk since it was opened. "
    "Reload the case (Case > Reload Case).":
        "書き込みませんでした — ケースを開いた後に、ケースフォルダーがディスク上で置き換えられました。"
        "ケースを再読み込みしてください（Case > Reload Case）。",
    "another unsaved file is the same file on disk": "未保存の別のファイルがディスク上で同じファイルです",
    "Not copied — the link {rel} changed while the question was open.":
        "コピーしませんでした — 質問を開いている間にリンク {rel} が変更されました。",
    "New case created without some unsaved edits: {dest}":
        "新しいケースを作成しました（一部の未保存の編集を除く）: {dest}",
    "No directories are registered in the Case Library.\n\n"
    "Add directories via Settings > Manage Case Library...":
        "ケースライブラリにディレクトリが登録されていません。\n\n"
        "設定 > ケースライブラリの管理... でディレクトリを追加してください。",
    "Choose a library to browse:": "参照するライブラリを選択してください:",
    "Default case directory set to:\n{directory}\n\n"
    "This directory will be used as the initial location when opening cases.":
        "デフォルトケースディレクトリを設定しました:\n{directory}\n\n"
        "このディレクトリはケースを開く際の初期場所として使用されます。",
    "Reset window size to default ({w}x{h})?": "ウィンドウサイズをデフォルト（{w}x{h}）にリセットしますか？",
    "Window size has been reset to default ({w}x{h}).": "ウィンドウサイズをデフォルト（{w}x{h}）にリセットしました。",
    "Text was loaded, but tree update failed.\n\n{e}\n\nYou can continue editing in the text editor.":
        "テキストを読み込みましたが、ツリーの更新に失敗しました。\n\n{e}\n\nテキストエディタでの編集は続けられます。",
    "File was saved as text, but tree refresh failed.\n\n{e}":
        "ファイルをテキストとして保存しましたが、ツリーの更新に失敗しました。\n\n{e}",
    "Failed to save the following files:\n{files}": "次のファイルの保存に失敗しました:\n{files}",
    "Remove all user-added files and directories from the file list for this case?\n"
    "The .foam-editor-files.json file will be deleted.":
        "このケースのファイルリストからユーザーが追加したファイルとディレクトリをすべて削除しますか？\n"
        ".foam-editor-files.json ファイルが削除されます。",
    "File name (will be created in {group}/):" : "ファイル名（{group}/ に作成されます）:",
    "New file name (in {dir}/):": "新しいファイル名（{dir}/ 内）:",
    "Could not read file:\n{e}": "ファイルを読み込めませんでした:\n{e}",
    "Could not write backup:\n{e}": "バックアップを書き込めませんでした:\n{e}",
    "Backup && Delete": "バックアップして削除",
    "Delete": "削除",
    "This action cannot be undone.": "この操作は元に戻せません。",
    "This file has unsaved changes.\nThis action cannot be undone.":
        "このファイルには未保存の変更があります。\nこの操作は元に戻せません。",
    "{name} has unsaved changes.": "{name} に未保存の変更があります。",
    "How would you like to duplicate this file?": "このファイルをどのように複製しますか？",
    "Save and Duplicate": "保存して複製",
    "Duplicate with Unsaved Changes": "未保存の変更を含めて複製",
    "Could not write file:\n{e}": "ファイルを書き込めませんでした:\n{e}",
    "Duplicate '{src}/' to '{dst}/'?\n\nSource:      {src_path}\nDestination: {dst_path}":
        "'{src}/' を '{dst}/' に複製しますか？\n\nソース:      {src_path}\n保存先: {dst_path}",
    "Failed to duplicate directory:\n{e}": "ディレクトリの複製に失敗しました:\n{e}",
    "The '0.orig' directory does not exist.\n\nDeletion aborted to prevent data loss.":
        "'0.orig' ディレクトリが存在しません。\n\nデータ損失を防ぐため削除を中止しました。",
    "Delete the '{group}/' directory and all its contents?\n\n{path}\n\nThis cannot be undone.":
        "'{group}/' ディレクトリとその内容をすべて削除しますか？\n\n{path}\n\nこの操作は元に戻せません。",
    "Could not delete directory:\n{e}": "ディレクトリを削除できませんでした:\n{e}",
    "Could not delete file:\n{e}": "ファイルを削除できませんでした:\n{e}",
    "Some files could not be deleted:\n{errors}": "一部のファイルを削除できませんでした:\n{errors}",
    "Could not copy case files:\n{e}": "ケースファイルをコピーできませんでした:\n{e}",
    "The selected directory does not contain 'system' or 'constant':\n\n{directory}\n\n"
    "This may not be a valid OpenFOAM case.\nOpen anyway?":
        "選択したディレクトリには 'system' または 'constant' が含まれていません:\n\n{directory}\n\n"
        "有効な OpenFOAM ケースでない可能性があります。\nそれでも開きますか？",
    "Delete '{node_name}'?": "'{node_name}' を削除しますか？",
    "Undo Tree Edit\tCtrl+Z": "ツリー編集を元に戻す\tCtrl+Z",
    "Redo Tree Edit\tCtrl+Shift+Z": "ツリー編集をやり直す\tCtrl+Shift+Z",
    "Undo Tree Edit": "ツリー編集を元に戻す",
    "Redo Tree Edit": "ツリー編集をやり直す",
    "Nothing to undo": "元に戻す操作はありません",
    "Nothing to redo": "やり直す操作はありません",
    "Undid tree change": "ツリーの変更を元に戻しました",
    "Redid tree change": "ツリーの変更をやり直しました",
    "{msg} (+{n} more file(s))": "{msg}（他 {n} ファイル）",
    "Could not parse the uncommented text:\n\n{e}": "コメントを外したテキストを解析できませんでした:\n\n{e}",
    "No entries found after removing comment markers.": "コメント記号を除去した後にエントリが見つかりませんでした。",
    "Could not apply the value to the selected node.": "選択したノードに値を適用できませんでした。",
    "Field Type must not be empty.": "フィールドタイプを入力してください。",
    "Patch '{name}' not found in {file}.": "'{name}' が {file} に見つかりません。",
    "Could not parse patch content:\n{e}": "パッチの内容を解析できませんでした:\n{e}",
    "No boundaryField found in {field}.": "{field} に boundaryField が見つかりません。",
    "Could not parse copied content:\n{e}": "コピーしたコンテンツを解析できませんでした:\n{e}",
    "No boundaryField in {file}.": "{file} に boundaryField がありません。",
    "Delete '{patch}' from {n} file(s)?\n\n{files}": "'{patch}' を {n} 件のファイルから削除しますか？\n\n{files}",
    "An empty entry will be added to {n} field file(s).\n"
    "Edit each cell to add boundary condition content.\n\nProceed?":
        "{n} 件のフィールドファイルに空のエントリを追加します。\n"
        "各セルを編集して境界条件の内容を追加してください。\n\n続けますか？",
    "Select which settings to reset to default values.\nThis action cannot be undone.":
        "デフォルト値にリセットする設定を選択してください。\nこの操作は元に戻せません。",
    "Please select at least one option to reset.": "リセットするオプションを少なくとも1つ選択してください。",
    "Are you sure you want to reset:\n\n{items}\nThis action cannot be undone.":
        "次の設定をリセットしてもよろしいですか:\n\n{items}\nこの操作は元に戻せません。",
    "Please restart the application for all changes to take effect.":
        "すべての変更を反映させるには、アプリケーションを再起動してください。",
    "Please select a file to remove.": "削除するファイルを選択してください。",
    "Please select a directory to remove.": "削除するディレクトリを選択してください。",
    "Please select a directory inside the case folder.": "ケースフォルダ内のディレクトリを選択してください。",
    "'{rel}' is already in the directory list.": "'{rel}' は既にディレクトリリストに含まれています。",
    "Please enter a URL.": "URLを入力してください。",
    "No matching boundary entries found in loaded files.": "読み込まれたファイルに一致する境界エントリが見つかりません。",
    "New patch name:": "新しいパッチ名:",
    "Patch '{name}' already exists in the boundary view.": "パッチ '{name}' は境界ビューに既に存在します。",
    "Open": "開く",
    "This case has no 0.orig/ directory to restore 0/ from.":
        "このケースには 0/ の復元元となる 0.orig/ ディレクトリがありません。",
    "This will delete 0/ and replace it with a fresh copy of "
    "0.orig/, discarding any edits made directly to 0/. Continue?":
        "0/ を削除して 0.orig/ の新しいコピーで置き換え、0/ に直接加えた編集を"
        "破棄します。続行しますか?",
    "This case already has results in: {dirs}.":
        "このケースには既に結果があります: {dirs}",
    "Re-running blockMesh will regenerate the mesh and may "
    "invalidate those results.":
        "blockMesh を再実行するとメッシュが再生成され、これらの結果が無効になる"
        "可能性があります。",
    "Re-running snappyHexMesh will regenerate the mesh and may "
    "invalidate those results.":
        "snappyHexMesh を再実行するとメッシュが再生成され、これらの結果が無効になる"
        "可能性があります。",
    "Re-running topoSet will regenerate cell/face sets and may "
    "invalidate those results.":
        "topoSet を再実行するとセル/面セットが再生成され、これらの結果が無効になる"
        "可能性があります。",
    "Neither paraFoam nor paraview could be found on PATH.":
        "PATH 上に paraFoam も paraview も見つかりませんでした。",

    # ── context-menu items ────────────────────────────────────────────────────
    "Copy Value\tCtrl+C": "値をコピー\tCtrl+C",
    "Paste Value\tCtrl+V": "値を貼り付け\tCtrl+V",
    "Add Entry After": "後にエントリを追加",
    "Add Child Entry": "子エントリを追加",
    "Duplicate": "複製",
    "Comment Out": "コメントアウト",
    "Restore from Comment": "コメントから復元",
    "Edit": "編集",
    "Create Entry": "エントリを作成",
    "Copy": "コピー",
    "Paste": "貼り付け",
    "Rename Boundary…": "境界名を変更…",
    "Copy as Markdown": "Markdownとしてコピー",
    "Copy as CSV": "CSVとしてコピー",
    "Copy as CSV (multi-line cells)": "CSVとしてコピー（セル内改行あり）",
    "Save File\tCtrl+S": "ファイルを保存\tCtrl+S",
    "Remove from extra files": "追加ファイルから削除",
    "Show in 3-D view as": "3-D ビューでの扱い",
    "Automatic": "自動判定",
    "Sampling (probes / sets / surfaces)": "サンプリング (probes / sets / surfaces)",
    "3-D view: {name} is now shown as {kind}.": "3-D ビュー: {name} を {kind} として表示します。",
    "automatic": "自動判定",
    "Duplicate...": "複製...",
    "Create Backup": "バックアップを作成",
    "Delete file...": "ファイルを削除...",

    # ── detail panel ──────────────────────────────────────────────────────────
    "No item selected": "選択なし",
    "Apply Value": "値を適用",
    "Apply Field Value": "フィールド値を適用",
    "Key": "キー",
    "Type": "型",
    "Key Help": "キーのヘルプ",
    "Key Supported In": "対応バージョン",
    "If Omitted": "省略した場合",
    "Defaults to {0}.": "既定値は {0} です。",
    "Required — OpenFOAM reads no default for this key.":
        "必須 — このキーに既定値はなく、省略するとエラーになります。",
    "Key Note": "キーのメモ",
    "Value": "値",
    "Choices": "選択肢",
    "Choice Help": "選択肢のヘルプ",
    "Choice Supported In": "選択肢の対応バージョン",
    "(newer releases not yet measured)": "(これより新しいリリースは未検証)",
    "Choice Note": "選択肢のメモ",
    "Field Type": "フィールドタイプ",
    "Field Name": "フィールド名",
    "Select a suggested value or type a custom value.": "推奨値を選択するかカスタム値を入力してください。",

    # ── boundary view panel ───────────────────────────────────────────────────
    "Transpose": "転置",
    "Swap rows (fields) and columns (patches)": "行（フィールド）と列（パッチ）を入れ替え",
    "When checked, clicking a cell opens its file in the editor\nand scrolls to that boundary entry.":
        "チェックすると、セルのクリックでエディタにファイルを開き、その境界エントリへスクロールします。",
    "When checked, clicking a cell opens its file in the editor\nand scrolls to the patch entry.":
        "チェックすると、セルのクリックでエディタにファイルを開き、そのパッチエントリへスクロールします。",
    "Copy Table": "テーブルをコピー",
    "Directory:": "ディレクトリ:",
    "Lines per cell:": "セルあたりの行数:",
    "Number of lines to display per cell": "セルあたりの表示行数",
    "Delete BoundaryField  '{patch}'": "BoundaryField '{patch}' を削除",
    "Rename Boundary  '{patch}'…": "境界名 '{patch}' を変更…",
    "Add BoundaryField...": "BoundaryField を追加...",
    "binary data": "バイナリデータ",
    "large data": "大きいデータ",
    "type {type};\nvalue: {desc} — edit in Text Editor":
        "型 {type};\n値: {desc} — テキストエディタで編集してください",

    # ── file list panel ───────────────────────────────────────────────────────
    "Changed files only": "変更済みファイルのみ",
    "Manage extra files…": "追加ファイルを管理…",

    # ── dialogs ───────────────────────────────────────────────────────────────
    "About Foam Dictionary Editor (FoDE)": "Foam Dictionary Editor (FoDE) について",
    "Version {v}": "バージョン {v}",
    "Close": "閉じる",
    "Cancel": "キャンセル",
    "OK": "OK",
    "Select All": "すべて選択",
    "Deselect All": "すべて選択解除",
    "Browse...": "参照...",
    "(incomplete)": "（未入力）",
    "Add Selected ({n})": "選択済みを追加 ({n})",
    "Add Directory...": "ディレクトリを追加...",
    "Add Directory to Case Library": "ケースライブラリにディレクトリを追加",
    "Remove Selected ({n})": "選択済みを削除 ({n})",
    "Delete Selected ({n})": "選択済みを削除 ({n})",
    "Manage Case Library": "ケースライブラリの管理",
    "Auto-detected (read-only)": "自動検出（読み取り専用）",
    "User-added directories": "ユーザー追加ディレクトリ",
    "$FOAM_TUTORIALS is not set or does not exist.": "$FOAM_TUTORIALS が設定されていないか存在しません。",
    "Clean Backup Files": "バックアップファイルを削除",
    "No backup files found in this case.": "このケースにバックアップファイルが見つかりません。",
    "{n} backup file(s) found in this case:": "このケースに {n} 件のバックアップファイルが見つかりました:",
    "Manage Extra Files & Directories": "追加ファイル＆ディレクトリの管理",
    "Extra files registered for this case:": "このケースに登録された追加ファイル:",
    "Directories scanned in full (all files loaded, like 0/).\n"
    "Check items and click Toggle Recursive to enable/disable recursive scan.":
        "完全スキャン対象のディレクトリ（0/ のようにすべてのファイルを読み込み）。\n"
        "チェックして再帰切替えをクリックして再帰スキャンを切り替えてください。",
    "Add Directory…": "ディレクトリを追加…",
    "Toggle Recursive": "再帰切替え",
    "Select Directory to Add": "追加するディレクトリを選択",
    "No case directory open": "ケースディレクトリが開かれていません",
    "Duplicate Case": "ケースを複製",
    "Source case:": "ソースケース:",
    "Save in:": "保存先:",
    "New case name:": "新しいケース名:",
    "Destination:": "保存先パス:",
    "Copy mode": "コピーモード",
    "Copy all files (full directory copy)": "すべてのファイルをコピー（ディレクトリ全体）",
    "Copy app-visible files only\n"
    "(system/controlDict, fvSchemes, fvSolution, …, constant/g, 0/, 0.orig/)":
        "アプリ表示ファイルのみコピー\n"
        "（system/controlDict, fvSchemes, fvSolution, …, constant/g, 0/, 0.orig/）",
    "Select Destination Directory": "保存先ディレクトリを選択",
    "Keyboard Shortcuts": "キーボードショートカット",
    # Help > Keyboard Shortcuts: section titles and row labels.
    "Application": "アプリケーション",
    "Find": "検索",
    "Find Next": "次を検索",
    "Find Previous": "前を検索",
    "Find in Tree": "ツリー内で検索",
    "Undo": "元に戻す",
    "Redo": "やり直す",
    "Cut": "切り取り",
    "Copy Value": "値をコピー",
    "Paste Value": "値を貼り付け",
    "Zoom In": "拡大",
    "Zoom Out": "縮小",
    "Reset Zoom": "拡大率をリセット",
    "Zoom (mouse)": "ズーム（マウス）",
    "BlockMesh 3-D viewer": "BlockMesh 3Dビューア",
    "Rotate": "回転",
    "Pan": "パン",
    "Zoom": "ズーム",
    "Reset camera": "カメラをリセット",
    "Isometric view": "等角投影ビュー",
    "Fly to point": "ポイントへ移動",
    "Wireframe / Surface": "ワイヤフレーム / サーフェス",
    "Point & line size": "点と線のサイズ",
    "Rename Boundary": "境界名を変更",
    'Rename "{name}" to:': '"{name}" を次の名前に変更:',
    "Apply to:": "適用先:",
    "Rename ({n} file{s})": "{n} 件{s}のファイルをリネーム",
    "Save as New Case": "新しいケースとして保存",
    "Unsaved edits in the current session are written into the new case.\n"
    "The original case is not modified.":
        "現在のセッションの未保存の編集は新しいケースに書き込まれます。\n"
        "元のケースは変更されません。",
    "Reset Settings": "設定のリセット",
    "Reset Options": "リセットオプション",
    "Application Settings (app_config.json)": "アプリケーション設定 (app_config.json)",
    "Reset the case directory, window size, saved session, theme, "
    "language, case library, and links":
        "ケースディレクトリ、ウィンドウサイズ、保存されたセッション、テーマ、"
        "言語、ケースライブラリ、リンクをリセット",
    "Schema Module Settings (schema_config.json)": "スキーマモジュール設定 (schema_config.json)",
    "Reset schema modules to default (controlDict, fvSchemes, fvSolution)":
        "スキーマモジュールをデフォルト（controlDict, fvSchemes, fvSolution）にリセット",
    "⚠️ Warning: This will delete the selected configuration files and restore default settings.":
        "⚠️ 警告: 選択した設定ファイルが削除され、デフォルト設定に戻ります。",
    "Reset Selected": "選択済みをリセット",
    "• Application Settings\n": "• アプリケーション設定\n",
    "• Schema Module Settings\n": "• スキーマモジュール設定\n",
    "✓ Application settings reset successfully\n  (window size restored to {w}x{h})":
        "✓ アプリケーション設定をリセットしました\n  （ウィンドウサイズを {w}x{h} に復元）",
    "  The window layout and size of this session are not saved.":
        "  このセッションのウィンドウレイアウトとサイズは保存されません。",
    "✗ Failed to reset app settings: {e}": "✗ アプリ設定のリセットに失敗しました: {e}",
    "✓ Schema module settings reset successfully": "✓ スキーマモジュール設定をリセットしました",
    "✗ Failed to reset schema settings: {e}": "✗ スキーマ設定のリセットに失敗しました: {e}",
    "\n\nPlease restart the application for all changes to take effect.":
        "\n\nすべての変更を反映させるには、アプリケーションを再起動してください。",
    "Schema Module Manager": "スキーマモジュールマネージャ",
    "Currently loaded schema modules:": "現在読み込まれているスキーマモジュール:",
    "Add Module from File": "ファイルからモジュールを追加",
    "Remove Selected": "選択済みを削除",
    "Save & Close": "保存して閉じる",
    "Select Schema Module File": "スキーマモジュールファイルを選択",
    "Please select a file within the 'schemas' directory.":
        "'schemas' ディレクトリ内のファイルを選択してください。",
    "Module '{name}' is already in the list.": "モジュール '{name}' は既にリストに含まれています。",
    "Please select a module to remove.": "削除するモジュールを選択してください。",
    "Confirm Removal": "削除の確認",
    "Remove module '{name}' from the list?": "モジュール '{name}' をリストから削除しますか？",
    "Saved": "保存しました",
    "Configuration saved and schemas reloaded successfully!":
        "設定を保存し、スキーマを再読み込みしました！",
    "Resources": "リソース",
    "OpenFOAM has two main distributions maintained by separate organizations. "
    "This application is not affiliated with either.":
        "OpenFOAM には別々の組織が管理する2つの主要ディストリビューションがあります。\n"
        "このアプリケーションはどちらとも関係ありません。",
    "OpenCFD / ESI Group  (openfoam.com)": "OpenCFD / ESI Group  (openfoam.com)",
    "OpenFOAM Foundation  (openfoam.org)": "OpenFOAM Foundation  (openfoam.org)",
    "Double-click a link to open it in your browser.": "リンクをダブルクリックしてブラウザで開きます。",
    "Add": "追加",
    "Remove": "削除",
    "Move Up": "上へ移動",
    "Move Down": "下へ移動",
    "Label:": "ラベル:",
    "URL:": "URL:",
    "Link": "リンク",
    "Edit boundary: {field} / {patch}": "境界を編集: {field} / {patch}",
    "Variable:": "変数:",
    "Patch:": "パッチ:",
    "Content:": "内容:",
    "Type:": "型:",
    "⚠ This patch contains large or binary data.\n"
    "The full value cannot be displayed here.\n"
    "Use the Text Editor tab to edit the complete content.":
        "⚠ このパッチには大きなまたはバイナリデータが含まれています。\n"
        "ここでは完全な値を表示できません。\n"
        "テキストエディタタブで完全な内容を編集してください。",
    "Select files to add from '{group}':": "'{group}' から追加するファイルを選択してください:",
    "New file in '{group}'...": "'{group}' に新しいファイル...",
    "Add files from '{group}'...": "'{group}' からファイルを追加...",
    "Add '{d}' to file list": "'{d}' をファイルリストに追加",
    "Remove '{group}' from file list": "'{group}' をファイルリストから削除",
    "Duplicate '{src}' → '{dst}'...": "'{src}' → '{dst}' に複製...",
    "Delete '0' directory...": "'0' ディレクトリを削除...",
    "Extra": "追加",
    "Manage…": "管理…",
    "Parsed successfully and tree updated": "正常に解析してツリーを更新しました",
    "Parse failed: {e}": "解析に失敗しました: {e}",
    "Reloaded text from current tree": "現在のツリーからテキストを再読み込みしました",
    "The mesh (constant/polyMesh/boundary) also names this patch and "
    "is not changed here. Rename it there too, or rebuild the mesh "
    "(blockMesh) after renaming it in blockMeshDict.":
        "メッシュ（constant/polyMesh/boundary）にもこのパッチ名がありますが、ここでは変更されません。"
        "そちらでも名前を変更するか、blockMeshDict で名前を変更したあとに"
        "メッシュを作り直してください（blockMesh）。",
    'A boundary named "{name}" already exists there.':
        '"{name}" という名前の境界は、そこにすでに存在します。',
    "Unsaved changes in {n} file(s) there will be lost too: {files}":
        "そこにある {n} 個のファイルの未保存の変更も失われます: {files}",
    "{names} is still running in the Terminal tab, in the open "
    "case, so this folder is not moved, renamed or deleted. "
    "Wait for it to finish, or stop it first.":
        "{names} が、開いているケースの Terminal タブでまだ実行中のため、"
        "このフォルダは移動・名前変更・削除しません。"
        "終わるのを待つか、先に停止してください。",
    "not an OpenFOAM application?": "OpenFOAM のアプリケーションではない?",
    "Its log names a program FoDE does not know as an OpenFOAM "
    "application, so it is unticked. A log is a text file and can name "
    "any command: tick it only if you know what it runs.":
        "このログに書かれているプログラムは、FoDE が OpenFOAM のアプリケーションとして"
        "知らないものなので、チェックを外してあります。ログはテキストファイルで、"
        "どんなコマンドでも書けます。何を実行するのか分かっている場合にだけチェックしてください。",
    "Reloaded text from current tree. Undo in the tree (Ctrl+Z) "
    "brings the typed text back.":
        "現在のツリーからテキストを再読み込みしました。"
        "ツリーで元に戻す（Ctrl+Z）と、入力したテキストが戻ります。",
    "Restoring 0/ first deletes it, with every edit made there "
    "since it was copied from 0.orig/.":
        "先に 0/ を復元すると 0/ は削除され、0.orig/ からコピーしたあとに"
        "そこで行った編集はすべて失われます。",
    "This vertex cannot be changed from the table. "
    "Edit the vertices list in the tree or the editor.":
        "この頂点は表からは変更できません。ツリーまたはエディタで vertices リストを編集してください。",
    "Vertex coordinates updated": "頂点座標を更新しました",
    "All files in '{group}' are already in the file list.":
        "'{group}' 内のすべてのファイルはすでにファイルリストにあります。",
    "Add files from '{group}'": "'{group}' からファイルを追加",

    # ── file dialog titles ────────────────────────────────────────────────────
    "Open OpenFOAM Case": "OpenFOAM ケースを開く",
    "Open OpenFOAM Case from Library": "ライブラリから OpenFOAM ケースを開く",
    "Select Source Case from Library": "ライブラリからソースケースを選択",
    "Select Default Case Directory": "デフォルトケースディレクトリを選択",

    # ── generate keywords dialog ──────────────────────────────────────────────
    "Generate OpenFOAM Keywords…": "OpenFOAM キーワードを生成…",
    "Scans the selected OpenFOAM installation (etc/caseDicts/, src/ and\n"
    "applications/ sources) and writes app_config/foam_keywords.json,\n"
    "which overrides the bundled foam_keywords.default.json.":
        "選択した OpenFOAM インストール (etc/caseDicts/、src/ と applications/ の\n"
        "ソース) をスキャンし、app_config/foam_keywords.json に書き出します。\n"
        "このファイルは同梱の foam_keywords.default.json より優先されます。",
    "Installation:": "インストール:",
    "No OpenFOAM installation found — browse to one, or source "
    "your OpenFOAM environment and reopen this dialog.":
        "OpenFOAM のインストールが見つかりません — 参照ボタンで指定するか、"
        "OpenFOAM 環境を source してからダイアログを開き直してください。",
    "This file overrides the bundled foam_keywords.default.json.":
        "このファイルは同梱の foam_keywords.default.json より優先されます。",

    # ── find OpenFOAM examples dialog ─────────────────────────────────────────
    "Find OpenFOAM Examples…": "OpenFOAM の例を検索…",
    "Find OpenFOAM Examples": "OpenFOAM の例を検索",
    "Search example usages in the OpenFOAM tutorials and etc/caseDicts templates":
        "OpenFOAM のチュートリアルと etc/caseDicts テンプレートから使用例を検索します",
    "OpenFOAM installation:": "OpenFOAM インストール:",
    "No OpenFOAM installation found — browse to one to enable searching.":
        "OpenFOAM のインストールが見つかりません — 参照ボタンで指定すると検索できます。",
    "Keyword or setting, e.g. #includeFunc": "キーワードまたは設定 (例: #includeFunc)",
    "All files": "すべてのファイル",
    "Tutorials": "チュートリアル",
    "caseDicts templates": "caseDicts テンプレート",
    "Search": "検索",
    "File": "ファイル",
    "First match": "最初の一致",
    "Compare with this case": "このケースと比較",
    "Duplicate this case…": "このケースを複製…",
    "Copy File": "ファイルをコピー",
    "Copy Selection": "選択範囲をコピー",
    "Browse…": "参照…",
    "Select OpenFOAM Installation Directory": "OpenFOAM インストールディレクトリを選択",
    "Not an OpenFOAM directory (no tutorials/ or etc/caseDicts/).":
        "OpenFOAM のディレクトリではありません (tutorials/ も etc/caseDicts/ もありません)。",
    "Select an OpenFOAM installation first.": "先に OpenFOAM インストールを選択してください。",
    "Enter a search keyword.": "検索キーワードを入力してください。",
    "Select at least one source to search.": "検索対象を 1 つ以上選択してください。",
    "Searching…": "検索中…",
    "Cancelling…": "キャンセル中…",
    "{count} matching file(s) found.": "{count} 件のファイルが一致しました。",
    "No matches found.": "一致するものが見つかりませんでした。",
    "Search failed: {msg}": "検索に失敗しました: {msg}",
    "Could not read file: {msg}": "ファイルを読み込めませんでした: {msg}",
    "{path}  ({count} matching line(s))": "{path}  ({count} 行が一致)",
    "Selection copied.": "選択範囲をコピーしました。",
    "File contents copied.": "ファイルの内容をコピーしました。",
    "No case open": "ケースが開かれていません",
    "Open a case first, then compare it with the example case.":
        "先にケースを開いてから、例のケースと比較してください。",

    # ── run tool options dialog (Tools menu "Run *") ──────────────────────────
    "Run {tool}": "{tool} を実行",
    "Run": "実行",
    "Extra options:": "追加オプション:",
    "Additional options (e.g. -time 0.5)": "その他のオプション（例: -time 0.5）",
    "Command:": "コマンド:",
    "(invalid extra options — unbalanced quote?)":
        "（追加オプションが不正です — 引用符が閉じていない可能性があります）",
    "Select dictionary file": "ディクショナリファイルを選択",
    "Alternative dictionary": "代替ディクショナリ",
    "Mesh region (multi-region case)": "メッシュリージョン（マルチリージョンケース）",
    "Overwrite the existing mesh instead of writing a new time directory":
        "新しい時間ディレクトリを作らず既存のメッシュを上書き",
    "Run all geometry checks (including non-standard)":
        "すべての形状チェックを実行（非標準を含む）",
    "Run all topology checks (including non-standard)":
        "すべてのトポロジーチェックを実行（非標準を含む）",
    "Write faulty cells/faces as sets in this format":
        "問題のあるセル/面をこの形式のセットとして書き出し",
    "e.g. system/blockMeshDict.v2": "例: system/blockMeshDict.v2",
    "e.g. fluid": "例: fluid",
    "e.g. vtk": "例: vtk",
    "Remove existing processor* directories first":
        "既存の processor* ディレクトリを先に削除",
    "Copy 0/ as-is instead of decomposing the fields":
        "場を分割せず 0/ をそのままコピー",
    "Decompose the latest time directory only": "最新の時間ディレクトリのみ分割",

    # ── File list: suffixed variants ──────────────────────────────────────────
    'A variant of {base}. OpenFOAM reads it only when a command names it (-dict …) or a script copies it over {base}; editing it does not change {base}.':
        '{base} の派生ファイルです。OpenFOAM がこれを読むのは、コマンドが名前で指定したとき（-dict …）か、スクリプトが {base} に上書きコピーしたときだけです。これを編集しても {base} は変わりません。',

    # ── Files changed outside FoDE (save guard, Reload File from Disk) ────────
    'File Changed on Disk':
        'ディスク上のファイルが変更されています',
    'Files Changed on Disk':
        'ディスク上のファイルが変更されています',
    'Reload File from Disk':
        'ファイルをディスクから再読み込み',
    'Reload from Disk':
        'ディスクから再読み込み',
    'Reloaded from disk: {name}':
        'ディスクから再読み込みしました: {name}',
    'Save Them Anyway':
        'それでも保存',
    'Save the Others Only':
        'ほかのファイルだけ保存',
    'These files were changed or deleted by another program after FoDE read them:\n\n{files}\n\nSaving them replaces those versions with yours.':
        'これらのファイルは、FoDE が読み込んだ後に別のプログラムによって変更または削除されました:\n\n{files}\n\n保存すると、それらの版があなたの版で置き換わります。',
    'This file was changed or deleted by another program after FoDE read it:\n\n{files}\n\nSaving replaces that version with yours. To see the other version first, cancel and use Reload File from Disk (F5), which discards your unsaved edits.\n\nSave anyway?':
        'このファイルは、FoDE が読み込んだ後に別のプログラムによって変更または削除されました:\n\n{files}\n\n保存すると、その版があなたの版で置き換わります。先にもう一方の版を見るには、キャンセルして「ファイルをディスクから再読み込み」(F5) を使ってください（保存していない編集は破棄されます）。\n\nそれでも保存しますか?',
    '{name} (deleted)':
        '{name}（削除済み）',
    '{name} has unsaved changes. Reloading replaces them with the file on disk. Reload?':
        '{name} には保存していない変更があります。再読み込みすると、それらはディスク上のファイルで置き換わります。再読み込みしますか?',
    '{name} no longer exists on disk.':
        '{name} はもうディスク上にありません。',

    # ── View Log Summary: advice ──────────────────────────────────────────────
    'A patch has no boundary condition':
        '境界条件のないパッチがあります',
    'Decomposition does not add up':
        '領域分割の数が合いません',
    'Dictionary syntax error':
        '辞書の書式エラー',
    'Did you mean "{suggestion}"?':
        '"{suggestion}" のことではありませんか?',
    "Every patch of the mesh needs an entry in each field's boundaryField, and {field} has none for {patch}. Add one, or check that the name matches constant/polyMesh/boundary exactly (names are case-sensitive). Tools > Check Case… finds these before a run.":
        'メッシュのすべてのパッチは各場の boundaryField に項目が必要ですが、{field} には {patch} の項目がありません。項目を追加するか、名前が constant/polyMesh/boundary と完全に一致しているか（大文字と小文字は区別されます）確認してください。Tools > Check Case… なら実行前に見つけられます。',
    'Missing entry: {key}':
        '項目がありません: {key}',
    'Missing file: {path}':
        'ファイルがありません: {path}',
    'No mesh':
        'メッシュがありません',
    'No pressure reference':
        '圧力の基準がありません',
    'Open {file}':
        '{file} を開く',
    'Open {file} at line {line}':
        '{file} の {line} 行目を開く',
    'OpenFOAM could not read the dictionary: "{message}". Look for an unbalanced brace or bracket, or a missing \';\', at or just before the line it names — the problem is often a line or two earlier.':
        'OpenFOAM は辞書を読めませんでした: "{message}"。示された行かその直前で、対応の取れていない括弧や抜けた \';\' を探してください — 原因は 1、2 行前にあることがよくあります。',
    'OpenFOAM does not know the {what} "{name}". It is usually a misspelling (names are case-sensitive), or a name from the other OpenFOAM fork or another version — the log lists the names this installation accepts.':
        'OpenFOAM は {what} "{name}" を知りません。たいていは綴り間違い（大文字と小文字は区別されます）か、もう一方の OpenFOAM フォークや別のバージョンの名前です — このインストールが受け付ける名前はログに一覧があります。',
    "OpenFOAM needs the entry {key} in {dict}, and it is not there. Add it — Find OpenFOAM Examples shows how the tutorials write it — or check its spelling, and that the entry before it ends with ';'.":
        "OpenFOAM は {dict} に項目 {key} を必要としていますが、ありません。追加してください（Find OpenFOAM Examples でチュートリアルでの書き方を確認できます）。または綴りと、その前の項目が ';' で終わっているかを確認してください。",
    'Patch type and boundary condition disagree':
        'パッチタイプと境界条件が食い違っています',
    'Temperature could not be calculated':
        '温度を計算できませんでした',
    'The case is set up for {want} processes but the run was started with {got}. Use mpirun -np {want}, or change numberOfSubdomains and run decomposePar again.':
        'ケースは {want} プロセス用に設定されていますが、実行は {got} プロセスで始まりました。mpirun -np {want} を使うか、numberOfSubdomains を変えて decomposePar を再実行してください。',
    "The mesh says the patch is of type {patch_type}, but {field} gives it {field_type}. For empty, symmetry, wedge and cyclic patches the field's type must be the patch's type. Change the field, or change the patch type in blockMeshDict and re-run blockMesh.":
        'メッシュではこのパッチのタイプは {patch_type} ですが、{field} は {field_type} を与えています。empty、symmetry、wedge、cyclic のパッチでは、場のタイプはパッチのタイプと同じでなければなりません。場を直すか、blockMeshDict でパッチのタイプを変えて blockMesh を再実行してください。',
    'The run crashed at time {time} with the Courant number at {courant}. Above about 1 most solvers become unstable: lower deltaT, or set adjustTimeStep yes with maxCo in controlDict so the solver chooses it.':
        '計算は時刻 {time} で、クーラン数 {courant} の状態で異常終了しました。クーラン数がおよそ 1 を超えるとほとんどのソルバーは不安定になります: deltaT を小さくするか、controlDict で adjustTimeStep yes と maxCo を設定してソルバーに選ばせてください。',
    'The solution diverged (floating point exception)':
        '解が発散しました（浮動小数点例外）',
    'The solution diverged and the run crashed. Common causes: a deltaT that is too large, a boundary condition that does not fit the flow, a poor mesh (run checkMesh), or schemes that are too aggressive for a first run.':
        '解が発散して計算が異常終了しました。よくある原因: 大きすぎる deltaT、流れに合わない境界条件、質の悪いメッシュ（checkMesh を実行してください）、初回の計算には攻めすぎたスキーム。',
    'The solver could not find {path}. Create it, copy it from a tutorial (Find OpenFOAM Examples), or check whether the case was written for another OpenFOAM version that names the file differently (Tools > Check Case… tells).':
        'ソルバーは {path} を見つけられませんでした。作成するか、チュートリアルからコピーする（Find OpenFOAM Examples）か、ファイル名の異なる別の OpenFOAM バージョン向けに書かれたケースでないか確認してください（Tools > Check Case… で分かります）。',
    "The solver could not find {path}. This case keeps its initial fields in {orig}/ — copy them with Tools > Restore 0/ from 0.orig, which is what the tutorial's Allrun does first.":
        'ソルバーは {path} を見つけられませんでした。このケースは初期場を {orig}/ に置いています — Tools > Restore 0/ from 0.orig でコピーしてください（チュートリアルの Allrun が最初に行う操作です）。',
    'The temperature could not be recovered from the energy — usually because the solution has already diverged and the energy is unphysical. Look at the boundary and initial conditions for T and p, and try a smaller deltaT.':
        'エネルギーから温度を求められませんでした — たいていは解がすでに発散し、エネルギーが非物理的になっているためです。T と p の境界条件と初期条件を見直し、deltaT を小さくしてみてください。',
    'There is no mesh yet (constant/polyMesh). Run blockMesh, or snappyHexMesh, first — Tools > Run blockMesh….':
        'まだメッシュ（constant/polyMesh）がありません。先に blockMesh か snappyHexMesh を実行してください — Tools > Run blockMesh…。',
    'Unknown name: {name}':
        '未知の名前: {name}',
    'What went wrong':
        '何が起きたか',
    'Wrong number of processes':
        'プロセス数が違います',
    'n ({n}) splits the domain into {product} pieces, but numberOfSubdomains is {count}. Make the product of n equal numberOfSubdomains.':
        'n ({n}) は領域を {product} 個に分けますが、numberOfSubdomains は {count} です。n の積を numberOfSubdomains と等しくしてください。',
    'the field':
        'その場',
    "{field} has no fixed value on any boundary, so its level is undefined. Set pRefCell and pRefValue (or pRefPoint) in the solver's dictionary in fvSolution (PISO, PIMPLE or SIMPLE), as the cavity tutorial does — or give {field} a fixedValue boundary such as an outlet.":
        '{field} はどの境界でも値が固定されていないため、水準が定まりません。cavity チュートリアルのように、fvSolution のソルバー辞書（PISO、PIMPLE、SIMPLE）に pRefCell と pRefValue（または pRefPoint）を設定するか、出口などで {field} に fixedValue の境界を与えてください。',
    "{key} is written in {dict}, yet OpenFOAM could not find it. That almost always means the entry before it is missing its closing ';' (so it swallowed {key}), or a brace is out of place. Check the line above it.":
        "{key} は {dict} に書かれているのに、OpenFOAM はそれを見つけられませんでした。ほぼ間違いなく、その前の項目の末尾の ';' が抜けている（そのため {key} を飲み込んだ）か、括弧の位置がずれています。その上の行を確認してください。",

    # ── Tools > Allrun Steps… ─────────────────────────────────────────────────
    'Allrun Steps':
        'Allrun のステップ',
    'Allrun Steps…':
        'Allrun のステップ…',
    'An earlier step was run again after it, so its results may be out of date — run it again.':
        'その後に前のステップが再実行されたため、結果が古い可能性があります — もう一度実行してください。',
    'Check Case found problems that will stop the solver:':
        'Check Case が、ソルバーを止める問題を見つけました:',
    'Done':
        '完了',
    'Done (check)':
        '完了（要確認）',
    'Failed':
        '失敗',
    'FoDE will send this to the terminal:':
        'FoDE は次をターミナルに送ります:',
    'For some steps the application could not be told (a shell variable).':
        '一部のステップは、実行するアプリケーションを特定できませんでした（シェル変数）。',
    'Incomplete':
        '未完了',
    'Running':
        '実行中',
    'It ran after an earlier step failed or did not finish, so its results may be wrong — run it again once that step is fixed.':
        '前のステップが失敗または未完了のまま実行されたため、結果が誤っている可能性があります — そのステップを直してから、もう一度実行してください。',
    'It sits inside an if/for block: the script may not run it.':
        'if/for ブロックの中にあるため、スクリプトが実行しない場合があります。',
    'Log':
        'ログ',
    'No {log} yet: the script will run this step.':
        '{log} はまだありません: スクリプトはこのステップを実行します。',
    'Not run':
        '未実行',
    'Not tracked: this command leaves no log.':
        '追跡しません: このコマンドはログを残しません。',
    'Open Log':
        'ログを開く',
    'Run From Here':
        'ここから実行',
    'Run This Step':
        'このステップを実行',
    'Running the Allrun again skips this step, because its log exists.':
        'ログがあるため、Allrun を再実行してもこのステップは飛ばされます。',
    'Save All and Run':
        'すべて保存して実行',
    "Show the case's Allrun as steps, each marked done, failed or not run from its log, and run them one at a time":
        'ケースの Allrun をステップとして表示し、それぞれをログから完了・失敗・未実行と判定して、1 つずつ実行します',
    'Some files have unsaved changes; the step reads its files from disk.':
        '保存していない変更のあるファイルがあります。ステップはファイルをディスクから読みます。',
    'State':
        '状態',
    'Step':
        'ステップ',
    'Steps the script runs in other directories are not listed.':
        'スクリプトがほかのディレクトリで実行するステップは表示しません。',
    'The application this step runs could not be told, so neither can its log.':
        'このステップが実行するアプリケーションを特定できないため、そのログも特定できません。',
    'The script always re-runs this step (-o/-a).':
        'スクリプトはこのステップを常に再実行します（-o/-a）。',
    'These logs exist and will be overwritten, so the steps run again: {logs}.':
        '次のログがすでにあり、上書きしてステップを再実行します: {logs}。',
    'This script has loops or conditions: the steps it holds are listed, but Run From Here is off, since its lines do not run in a straight line.':
        'このスクリプトにはループや条件分岐があります: 含まれるステップは表示しますが、行が一直線には実行されないため「ここから実行」は使えません。',
    'running an Allrun step':
        'Allrun のステップを実行する',
    '{case} has no Allrun script. Tutorials keep their workflow in one; FoDE can write one from the case\'s log files.':
        '{case} には Allrun スクリプトがありません。チュートリアルは手順を Allrun に書いています。FoDE はケースのログファイルから Allrun を書くことができます。',
    '{log} ends with End.':
        '{log} は End で終わっています。',
    '{log} has neither End nor an error: the step is still running, or was stopped.':
        '{log} には End もエラーもありません: ステップが実行中か、途中で止められました。',
    '{log} has neither End nor an error, and nothing is writing it any more: the step was stopped or killed.':
        '{log} には End もエラーもなく、もう書き込んでいるプロセスもありません: ステップは途中で止められたか、強制終了されました。',
    '{log} is being written: the step is running now.':
        '{log} に書き込み中です: ステップは今実行中です。',
    '{log} holds an error. Double-click to see it explained in View Log Summary.':
        '{log} にエラーがあります。ダブルクリックすると View Log Summary で説明を表示します。',
    'Script:':
        'スクリプト:',
    'Which script?':
        'どのスクリプト?',
    'This case has a serial Allrun and an Allrun-parallel. Which one should run?':
        'このケースには逐次実行の Allrun と Allrun-parallel があります。どちらを実行しますか?',
    'Add Command':
        'コマンドを追加',
    'Add Command…':
        'コマンドを追加…',
    'Add a line to the script below the selected step. An OpenFOAM application is written with runApplication, so it gets a log.':
        '選択したステップの下にスクリプトの行を追加します。OpenFOAM のアプリケーションは runApplication で書かれるので、ログが残ります。',
    'Added by you. An OpenFOAM application is written with runApplication, so it writes a log; anything else is written as you typed it.':
        'あなたが追加した行です。OpenFOAM のアプリケーションは runApplication で書かれるのでログが残ります。それ以外は入力したとおりに書かれます。',
    'Added for Allrun-parallel, and written there only: decomposePar splits the case before the parallel run, reconstructPar puts the results back into time directories after it.':
        'Allrun-parallel のために追加され、そこにだけ書かれます。decomposePar は並列計算の前にケースを分割し、reconstructPar は計算の後に結果を時刻ディレクトリに戻します。',
    'Allrun-parallel only':
        'Allrun-parallel のみ',
    'Also create Allrun-parallel ({n} processors): the steps before the solver go in an Allrun.pre that both scripts call':
        'Allrun-parallel（{n} プロセッサ）も作成: ソルバーより前のステップは、両方のスクリプトが呼び出す Allrun.pre に入ります',
    'Command to add below the selected step (for example decomposePar):':
        '選択したステップの下に追加するコマンド（例: decomposePar）:',
    'Needs a solver step and a decomposeParDict with more than one subdomain.':
        'ソルバーのステップと、サブドメインが 2 つ以上の decomposeParDict が必要です。',
    'Remove a command you added.':
        '追加したコマンドを削除します。',
    'The case already has {files}.':
        'このケースにはすでに {files} があります。',
    'Tick the {solver} step: Allrun.pre ends and Allrun-parallel starts there.':
        '{solver} のステップにチェックを入れてください。そこで Allrun.pre が終わり、Allrun-parallel が始まります。',
    'added by you':
        'あなたが追加',
    '{script}: {done} of {total} steps done; {app} is running.':
        '{script}: {total} ステップ中 {done} ステップ完了。{app} を実行中です。',
    '{script}: {done} of {total} steps done.':
        '{script}: {total} ステップ中 {done} ステップ完了。',

    # ── Tools > Create Allrun from Logs… ──────────────────────────────────────
    "A step rewrites 0/ and the case has no 0.orig/, so running the Allrun again starts from the last run's fields. Tutorials keep a clean copy in 0.orig/.":
        '0/ を書き換えるステップがあるのに 0.orig/ がないため、Allrun をもう一度実行すると前回の実行結果の場から始まります。チュートリアルは元の状態を 0.orig/ に保存しています。',
    'Added by FoDE: copies 0.orig/ to 0/ after meshing, so every run starts from the same initial fields.':
        'FoDE が追加: メッシュ生成の後に 0.orig/ を 0/ にコピーし、毎回同じ初期場から実行が始まるようにします。',
    'Allclean would delete: {files}.':
        'Allclean は次のファイルを削除します: {files}。',
    'Also create Allclean':
        'Allclean も作成する',
    'Also create Allclean (the case already has one)':
        'Allclean も作成する（このケースにはすでにあります）',
    'Could not write the script: {error}':
        'スクリプトを書き込めませんでした: {error}',
    'Create':
        '作成',
    'Create Allrun from Logs':
        'ログから Allrun を作成',
    'Create Allrun from Logs…':
        'ログから Allrun を作成…',
    'Created {files}.':
        '{files} を作成しました。',
    'Down':
        '下へ',
    'Found no steps: the case has no log.* files from OpenFOAM applications, and no blockMeshDict or controlDict application to suggest them from.':
        'ステップが見つかりません: OpenFOAM アプリケーションの log.* ファイルがなく、ステップを推測する元になる blockMeshDict や controlDict の application もありません。',
    "Foundation's cleanCase deletes every file that has a .orig copy beside it.":
        'Foundation 版の cleanCase は、隣に .orig のコピーがあるファイルをすべて削除します。',
    'From {log}.':
        '{log} から。',
    'Its log ends with an error, so it is unticked. Tick it if the step belongs in the run and fix the cause before running the Allrun.':
        'ログがエラーで終わっているため、チェックを外しています。このステップが必要ならチェックを入れ、Allrun を実行する前に原因を直してください。',
    'Its log has neither End nor an error: the run was stopped or is still running.':
        'ログには End もエラーもありません: 実行が途中で止められたか、まだ実行中です。',
    'Its log is older than the parallel run, but in a fresh run there is nothing to reconstruct before it, so it was moved after it.':
        'ログは並列実行より古いのですが、最初から実行する場合はその前に再構築するものがないため、並列実行の後へ移動しました。',
    'Its place is a guess: topoSet can come before or after snappyHexMesh, depending on what its sets are for. Move it if needed.':
        '位置は推測です: topoSet は、作るセットの用途によって snappyHexMesh の前にも後にも来ます。必要なら移動してください。',
    'Logs left out: {logs}.':
        '含めなかったログ: {logs}。',
    'No log says this step ran; suggested because the case has {file}.':
        'このステップを実行したログはありません。ケースに {file} があるため提案しています。',
    'No ticked step makes the mesh, so the Allclean keeps constant/polyMesh instead of calling cleanCase, which would delete it.':
        'メッシュを作るステップにチェックがないため、Allclean は cleanCase を呼ばずに constant/polyMesh を残します（cleanCase はこれを削除します）。',
    'Only commands that wrote a log are listed: a cp, a foamDictionary edit or a tool run without tee is not. A tool run twice appears once, and edits made between steps are not replayed.':
        'ログを書いたコマンドだけを表示します: cp、foamDictionary による編集、tee なしで実行したツールは含まれません。2 回実行したツールは 1 回だけ表示され、ステップの間に行った編集は再現されません。',
    'The Allrun restores 0/ from 0.orig/: make changes to initial and boundary conditions in 0.orig/, or they are lost on the next run.':
        'Allrun は 0/ を 0.orig/ から復元します: 初期条件や境界条件の変更は 0.orig/ で行ってください。そうしないと次の実行で失われます。',
    'The case has no logs, so these steps are suggested from its dictionaries. Check them and their order before creating the script.':
        'ケースにログがないため、これらのステップは辞書から推測したものです。スクリプトを作成する前に、ステップとその順序を確認してください。',
    'This case already has an Allrun; FoDE never replaces one. Tools > Allrun Steps… shows its steps.':
        'このケースにはすでに Allrun があります。FoDE は既存の Allrun を置き換えません。Tools > Allrun Steps… でそのステップを表示できます。',
    'This tool only reports and changes nothing a later step reads, so it is unticked. Tick it to keep the check in the script.':
        'このツールは結果を表示するだけで、後のステップが読むものを何も変えないため、チェックを外しています。スクリプトにこの確認を残すならチェックを入れてください。',
    'Untick a step to leave it out; drag a step, or use Up and Down, to move it.':
        'チェックを外したステップは含めません。ステップはドラッグするか「上へ」「下へ」で移動できます。',
    'Write an Allrun (and Allclean) for this case from its log files':
        'このケースのログファイルから Allrun（と Allclean）を書きます',
    'Write an Allrun and Allclean for a case that has none, from the commands its log files record':
        'Allrun のないケースに、ログファイルが記録したコマンドから Allrun と Allclean を書きます',
    'added':
        '追加',
    'changes nothing':
        '変更なし',
    'did not finish':
        '未完了',
    'failed':
        '失敗',
    'moved':
        '移動',
    'position guessed':
        '位置は推測',
    'suggested':
        '提案',
    '{file} appeared while the dialog was open and was left as it is.':
        'ダイアログを開いている間に {file} ができたため、そのままにしました。',
    '{log}: an earlier run of a listed step':
        '{log}: 一覧にあるステップの以前の実行',
    "{log}: not an OpenFOAM application's log":
        '{log}: OpenFOAM アプリケーションのログではありません',

    # ── Check Case… (Tools menu) ──────────────────────────────────────────────
    "Boundary conditions were not checked: there is no mesh yet, and this case's mesh does not come from blockMeshDict alone. Check again after meshing.":
        '境界条件はチェックしていません: まだメッシュがなく、このケースのメッシュは blockMeshDict だけからは決まりません。メッシュ生成の後にもう一度チェックしてください。',
    'Check Again':
        '再チェック',
    'Check Case':
        'ケースをチェック',
    'Check Case…':
        'ケースをチェック…',
    'Double-click a problem to open the file at that line.':
        '問題をダブルクリックすると、そのファイルの該当行を開きます。',
    'Look for the classic mistakes that stop a first run — missing boundary conditions, mismatched patch types, a controlDict that writes nothing, a wrong decomposition — before running':
        '初回の実行を止める典型的な間違い（境界条件の抜け、パッチタイプの不一致、何も書き出さない controlDict、誤った領域分割など）を実行前に探します',
    'Multi-region case: boundary conditions are checked once the region meshes exist.':
        'マルチリージョンのケース: 境界条件は各リージョンのメッシュができてからチェックします。',
    'No problems found in {case}.':
        '{case} に問題は見つかりませんでした。',
    'Patch {patch} is of type {patch_type} in the mesh, so {field} must give it type {patch_type} too, not {field_type} — the solver stops with "inconsistent patch and patchField types".':
        'パッチ {patch} はメッシュ上でタイプ {patch_type} なので、{field} でも {field_type} ではなく {patch_type} にする必要があります — ソルバーは "inconsistent patch and patchField types" で停止します。',
    'Problem':
        '問題',
    'Severity':
        '重要度',
    'The run starts at time {start}, which is already endTime ({end}), so the solver will do nothing. To run further, raise endTime.':
        '計算は時刻 {start} から始まりますが、これはすでに endTime ({end}) なので、ソルバーは何もしません。続けて計算するには endTime を大きくしてください。',
    'There is no 0/ directory, so the solver will stop with "cannot find file 0/…". This case keeps its initial fields in 0.orig/ — copy them with Tools > Restore 0/ from 0.orig (what the tutorial\'s Allrun does first).':
        '0/ ディレクトリがないため、ソルバーは "cannot find file 0/…" で停止します。このケースは初期場を 0.orig/ に置いています — Tools > Restore 0/ from 0.orig でコピーしてください（チュートリアルの Allrun が最初に行う操作です）。',
    'Warning':
        '警告',
    'Where':
        '場所',
    'constant/{name} is missing, and {solver} reads it.':
        'constant/{name} がありませんが、{solver} はこれを読みます。',
    'deltaT ({delta_t}) is longer than the whole run ({run}), so the solver takes at most a single step, past endTime.':
        'deltaT ({delta_t}) が計算全体の長さ ({run}) より長いため、ソルバーは endTime を越える 1 ステップしか進みません。',
    'numberOfSubdomains is {count}, but the case is decomposed into {pieces} — re-run decomposePar before a parallel run.':
        'numberOfSubdomains は {count} ですが、ケースは {pieces} 個に分割されています — 並列計算の前に decomposePar を再実行してください。',
    'stopAt is {value}, so the solver will stop right after it starts. Set it back to endTime unless that is what you want.':
        'stopAt が {value} なので、ソルバーは開始直後に停止します。意図したものでなければ endTime に戻してください。',
    'system/controlDict is missing — every solver reads it.':
        'system/controlDict がありません — すべてのソルバーがこれを読みます。',
    'writeInterval ({interval}) is longer than the run ({run}), so no results will be written.':
        'writeInterval ({interval}) が計算の長さ ({run}) より長いため、結果は何も書き出されません。',
    'writeInterval is {interval} time steps, but the run is only {run} steps long, so no results will be written.':
        'writeInterval は {interval} タイムステップですが、計算は {run} ステップしかないため、結果は何も書き出されません。',
    '{case}: {errors} error(s) that will stop a run, {warnings} warning(s).':
        '{case}: 実行を止めるエラー {errors} 件、警告 {warnings} 件。',
    "{field} gives patch {patch} type {field_type}, but the mesh patch is of type {patch_type}. Change the field's type, or the patch's type (in blockMeshDict, then re-run blockMesh).":
        '{field} はパッチ {patch} にタイプ {field_type} を与えていますが、メッシュ上のパッチは {patch_type} です。場のタイプを変えるか、パッチのタイプを変えてください（blockMeshDict を直して blockMesh を再実行）。',
    '{field} has entries that match no patch of the mesh: {entries}. A misspelt patch name?':
        '{field} に、メッシュのどのパッチにも一致しない項目があります: {entries}。パッチ名の綴り間違いではありませんか?',
    '{field} has no boundaryField entry for patch {patches}, so the solver will stop with "Cannot find patchField entry". Add an entry for it, or check its spelling against the mesh.':
        '{field} の boundaryField にパッチ {patches} の項目がないため、ソルバーは "Cannot find patchField entry" で停止します。項目を追加するか、メッシュのパッチ名と綴りを照らし合わせてください。',
    '{method} decomposition n ({n}) makes {product} pieces, but numberOfSubdomains is {count}, so decomposePar will stop with "Wrong number of … divisions".':
        '{method} 分割の n ({n}) は {product} 個に分けますが、numberOfSubdomains は {count} なので、decomposePar は "Wrong number of … divisions" で停止します。',
    '{path}: boundaryField not checked — it uses an #include or $macro that could not be followed.':
        '{path}: boundaryField はチェックしていません — たどれない #include または $macro を使っています。',
    '{solver} on this OpenFOAM reads constant/{want}, but the case has {have} — the OpenFOAM Foundation name for it. Copy it to {want} and check its entries, which differ between the two.':
        'この OpenFOAM の {solver} は constant/{want} を読みますが、ケースにあるのは {have}（OpenFOAM Foundation での名前）です。{want} にコピーし、両者で異なる項目を確認してください。',
    '…and {n} more — see Tools > Check Case….':
        '…ほか {n} 件 — Tools > Check Case… を参照してください。',

    # ── Run decomposePar… / Run Solver… (Tools menu) ──────────────────────────
    "Run decomposePar…": "decomposePar を実行…",
    "Choose options and run decomposePar in the terminal panel to "
    "split the case for a parallel run (system/decomposeParDict)":
        "オプションを選択して decomposePar をターミナルパネルで実行し、"
        "並列計算用にケースを分割します (system/decomposeParDict)",
    "Run Solver…": "ソルバーを実行…",
    "Run the solver named in system/controlDict (or another one) "
    "in the terminal panel, optionally in parallel":
        "system/controlDict で指定されたソルバー（または別のソルバー）を"
        "ターミナルパネルで実行します。並列実行も可能です",
    "Run Solver": "ソルバーを実行",
    "Solver:": "ソルバー:",
    "No decomposeParDict": "decomposeParDict がありません",
    "This case has no system/decomposeParDict, which "
    "decomposePar needs to split the case.":
        "このケースには system/decomposeParDict がありません。"
        "decomposePar がケースを分割するには必要です。",
    "This case is already decomposed ({dirs}). decomposePar "
    "refuses to overwrite them unless -force is given.":
        "このケースはすでに分割されています ({dirs})。"
        "-force を指定しないと decomposePar は上書きしません。",
    "system/controlDict not found — type the solver name.":
        "system/controlDict が見つかりません — ソルバー名を入力してください。",
    "controlDict has no application entry — type the solver name.":
        "controlDict に application エントリがありません — "
        "ソルバー名を入力してください。",
    "From system/controlDict: application {app}, solver module "
    "{module} (foamRun reads it from controlDict itself).":
        "system/controlDict より: application {app}、ソルバーモジュール "
        "{module}（foamRun が controlDict から直接読み込みます）。",
    "From system/controlDict: application {app}, region solvers "
    "{regions}.":
        "system/controlDict より: application {app}、リージョンソルバー "
        "{regions}。",
    "From system/controlDict: application {app}.":
        "system/controlDict より: application {app}。",
    "No mesh found (constant/polyMesh) — run blockMesh or "
    "snappyHexMesh first.":
        "メッシュが見つかりません (constant/polyMesh) — "
        "先に blockMesh または snappyHexMesh を実行してください。",
    "startFrom is latestTime, so the run continues from {t}.":
        "startFrom が latestTime のため、{t} から計算を継続します。",
    "startFrom is {mode}, so existing results may be "
    "overwritten.":
        "startFrom が {mode} のため、既存の結果が上書きされる可能性があります。",
    "Existing results may be overwritten.":
        "既存の結果が上書きされる可能性があります。",
    "Parallel runs need a decomposed case — run "
    "Tools > Run decomposePar… first.":
        "並列実行には分割済みのケースが必要です — "
        "先に Tools > Run decomposePar… を実行してください。",
    "Save all unsaved files first (the solver reads them from disk)":
        "未保存のファイルを先にすべて保存（ソルバーはディスクから読み込みます）",
    "Run in parallel  (mpirun -np {n} … -parallel)":
        "並列実行  (mpirun -np {n} … -parallel)",
    "(enter a solver name: letters, digits, _ . + - only)":
        "（ソルバー名を入力してください: 英数字と _ . + - のみ）",
    "Solver not started": "ソルバーを開始しませんでした",
    "Existing {log}:": "既存の {log}:",
    "Command still running": "コマンドを実行中です",
    "{names} is still running in the Terminal tab.\n"
    "{action} stops it, and a solver stopped this way does not "
    "write its current time step.\n\nContinue anyway?":
        "Terminal タブで {names} がまだ実行中です。\n"
        "{action}とこれが停止し、この方法で停止したソルバーは現在の時間ステップを"
        "書き出しません。\n\nそれでも続けますか?",
    "Closing FoDE": "FoDE を閉じる",
    "This program comes with ABSOLUTELY NO WARRANTY. It edits, copies "
    "and deletes files in your cases; use it at your own risk, and keep "
    "backups of any case you cannot regenerate. The terms are sections "
    "15 and 16 of the licence.":
        "本プログラムは完全に無保証です。ケース内のファイルを編集・コピー・削除"
        "するため、ご自身の責任でお使いください。再生成できないケースはバック"
        "アップを取っておいてください。条件はライセンスの第 15 条・第 16 条に"
        "定められています。",
    "{names} is still running in the Terminal tab. Wait for it to "
    "finish before {what}.":
        "Terminal タブで {names} がまだ実行中です。{what}前に、終了するまで"
        "待ってください。",
    "running another command": "別のコマンドを実行する",
    "reconstructing the case": "ケースを再構築する",
    "deleting processor* directories": "processor* ディレクトリを削除する",
    "Run reconstructPar…": "reconstructPar を実行…",
    "Choose options and run reconstructPar in the terminal panel to "
    "merge a parallel run's processor* results back into the case":
        "オプションを選択して reconstructPar をターミナルパネルで実行し、"
        "並列計算の processor* の結果をケースに戻します",
    "Delete processor* Directories…": "processor* ディレクトリを削除…",
    "Permanently delete the processor* directories, only after "
    "checking that everything in them also exists at the case root":
        "processor* ディレクトリを完全に削除します。中身がすべてケースルートにも"
        "存在することを確認した後にのみ実行します",
    "Case not decomposed": "ケースが分割されていません",
    "This case has no processor* directories to reconstruct from.":
        "このケースには再構築元となる processor* ディレクトリがありません。",
    "Not yet at the case root: {times}.": "まだケースルートにない時刻: {times}。",
    "Every time in processor* is already at the case root, so with "
    "-newTimes there is nothing new to reconstruct.":
        "processor* のすべての時刻がすでにケースルートにあるため、-newTimes では"
        "新たに再構築するものはありません。",
    "Nothing to delete": "削除するものがありません",
    "This case has no processor* directories.":
        "このケースには processor* ディレクトリがありません。",
    "processor* directories not deleted": "processor* ディレクトリを削除しませんでした",
    "Deleting them now could lose data:":
        "いま削除すると、データが失われるおそれがあります:",
    "… and {n} more.": "…ほか {n} 件。",
    "Nothing was deleted.": "何も削除していません。",
    "Delete processor* directories?": "processor* ディレクトリを削除しますか?",
    "Everything that will be deleted also exists at the case root, "
    "checked file by file: each file is complete and matches the mesh. "
    "This cannot be undone.":
        "削除されるものはすべてケースルートにも存在することを、ファイルごとに"
        "確認済みです（各ファイルが最後まで書き込まれ、メッシュと一致すること）。"
        "この操作は元に戻せません。",
    "Read compressed files to the end first ({n} .gz files, {size} — this "
    "can take a few minutes)":
        "先に圧縮ファイルを最後まで読んで確認する（.gz ファイル {n} 個、{size}。"
        "数分かかることがあります）",
    "{n} compressed files ({size}) will be checked at their start only: one "
    "cut off part-way would not be detected.":
        "圧縮ファイル {n} 個（{size}）は先頭だけを確認します。途中で切れた"
        "ファイルがあっても検出されません。",
    "time {t}: {files} at the case root are cut off (incomplete) — run "
    "reconstructPar -time {t} again":
        "時刻 {t}: ケースルートの {files} が途中で切れています（不完全）— "
        "reconstructPar -time {t} をもう一度実行してください",
    "time {t}: {files} at the case root have no valid FoamFile header — run "
    "reconstructPar -time {t} again":
        "時刻 {t}: ケースルートの {files} に正しい FoamFile ヘッダがありません — "
        "reconstructPar -time {t} をもう一度実行してください",
    "time {t}: {files} at the case root hold a different number of values "
    "than the mesh (file ≠ mesh), left from another mesh — run reconstructPar "
    "-time {t} again":
        "時刻 {t}: ケースルートの {files} は値の個数がメッシュと異なります"
        "（ファイル ≠ メッシュ）。別のメッシュでの計算の残りです — "
        "reconstructPar -time {t} をもう一度実行してください",
    "{procs} is working in this case — wait for it to finish, since the "
    "files may still be changing":
        "{procs} がこのケースで動作中です。ファイルがまだ変わる可能性があるため、"
        "終了を待ってください",
    "Permanently delete {size} from the processor* directories?":
        "processor* ディレクトリから {size} を完全に削除しますか?",
    "Permanently delete the processor* directories entirely ({size})?":
        "processor* ディレクトリを丸ごと完全に削除しますか（{size}）?",
    "Kept: the latest time ({t}) and the decomposed mesh, so the "
    "run can continue in parallel without decomposePar.":
        "残すもの: 最新の時刻（{t}）と分割済みメッシュ。decomposePar なしで並列計算を"
        "続けられます。",
    "Continuing this run in parallel later will need decomposePar again.":
        "後でこの計算を並列で続ける場合は、もう一度 decomposePar が必要です。",
    "Keep the latest time ({t}) and the decomposed mesh":
        "最新の時刻（{t}）と分割済みメッシュを残す",
    "Deleting processor* data…": "processor* のデータを削除しています…",
    "Deleting {path}…": "{path} を削除しています…",
    "Stop": "停止",
    "Stopping…": "停止しています…",
    "Stop Background Run": "Stop Background Run",
    "Ask the solver running in the background in this case to write "
    "the current time and stop (stopAt writeNow)":
        "このケースでバックグラウンド実行中のソルバーに、現在の時刻を書き出して"
        "停止するよう求めます（stopAt writeNow）",
    "Ask {name} (pid {pid}) to write the current time and stop?\n\n"
    "This sets stopAt writeNow in system/controlDict, which the "
    "running solver re-reads. FoDE puts the original stopAt back "
    "once the run has ended — when it is next open on this case, "
    "if it is closed before then.":
        "{name}（pid {pid}）に、現在の時刻を書き出して停止するよう求めますか?\n\n"
        "system/controlDict に stopAt writeNow を設定します。実行中のソルバーは"
        "これを読み直します。実行が終わると、FoDE が元の stopAt に戻します"
        "（それまでに FoDE を閉じた場合は、次にこのケースを開いたときに戻します）。",
    "Asked {name} to stop: it writes the current time at its next "
    "step and exits. FoDE tells you when it has.":
        "{name} に停止を求めました。次のステップで現在の時刻を書き出して終了します。"
        "終了したら FoDE がお知らせします。",
    " ({n} not reconstructed)": "（{n} 個が未再構築）",
    " — times {times}": " — 時刻 {times}",
    "Background run stopped": "バックグラウンド実行の停止",
    '(other)': '（その他）',
    'Add Function Object': '関数オブジェクトの追加',
    'Add Function Object…': 'Add Function Object…',
    "Add a post-processing function object — probes, a line graph, forces, … — from your OpenFOAM installation's templates: system/<name> plus #includeFunc in controlDict": 'OpenFOAM インストールのテンプレートから後処理用の関数オブジェクト（probes、線上のグラフ、forces など）を追加します: system/<name> と controlDict の #includeFunc',
    "Choose a function object from your OpenFOAM installation's templates and fill in its settings. FoDE writes it to system/<name> and adds #includeFunc <name> to controlDict, as the tutorials do.": 'OpenFOAM インストールのテンプレートから関数オブジェクトを選び、設定を入力してください。FoDE はチュートリアルと同じように、それを system/<name> に書き、controlDict に #includeFunc <name> を追加します。',
    'Choose a template on the left.': '左からテンプレートを選んでください。',
    "Field names, separated by spaces. ▾ lists this case's fields.": 'フィールド名を空白で区切って入力します。▾ でこのケースのフィールドを選べます。',
    'File to be written:': '書き出すファイル:',
    'Name:': '名前:',
    'Name: letters, digits and _ only, starting with a letter.': '名前: 英字で始まり、英数字と _ のみ使えます。',
    'Name: {name} is already used in this case (in controlDict or as system/{name}) — choose another.': '名前: {name} はこのケースですでに使われています（controlDict 内、または system/{name}）— 別の名前にしてください。',
    'No OpenFOAM installation found': 'OpenFOAM のインストールが見つかりません',
    "One point per line, as x y z, in the mesh's coordinates.": '1 行に 1 点ずつ、メッシュの座標で x y z の形で入力します。',
    "Patch names, separated by spaces. ▾ lists this case's patches.": 'パッチ名を空白で区切って入力します。▾ でこのケースのパッチを選べます。',
    'Pick from this case': 'このケースから選ぶ',
    'Search (name or description)': '検索（名前または説明）',
    'Templates from: {path}': 'テンプレートの場所: {path}',
    "The function-object templates come from an OpenFOAM installation, and none was found. Source OpenFOAM's bashrc before starting FoDE, or choose an installation in Tools > Find OpenFOAM Examples….": '関数オブジェクトのテンプレートは OpenFOAM のインストールから読みますが、見つかりませんでした。FoDE を起動する前に OpenFOAM の bashrc を読み込むか、Tools > Find OpenFOAM Examples… でインストールを選んでください。',
    'This case has no system/controlDict to add a function object to.': 'このケースには関数オブジェクトを追加する system/controlDict がありません。',
    'This function object has no settings to fill in.': 'この関数オブジェクトには入力する設定がありません。',
    'This template holds code FoDE cannot turn into a form. Edit it as text below.': 'このテンプレートには FoDE が入力欄にできないコードが含まれています。下のテキストを直接編集してください。',
    'Three numbers: x y z.': '3 つの数値: x y z。',
    'a field name, e.g. p': 'フィールド名（例: p）',
    'a number': '数値',
    'a patch name': 'パッチ名',
    "controlDict's functions entry is not a dictionary FoDE can add to. Nothing was written; add #includeFunc {name} to it by hand after creating system/{name}.": 'controlDict の functions は FoDE が追加できる辞書の形ではありません。何も書き込んでいません。system/{name} を作成した上で、#includeFunc {name} を手で追加してください。',
    'field names, e.g. p U': 'フィールド名（例: p U）',
    'one point per line: x y z': '1 行に 1 点: x y z',
    'patch names, e.g. inlet outlet': 'パッチ名（例: inlet outlet）',
    'system/controlDict has unsaved edits. Save or reload it first: adding a function object writes to it.': 'system/controlDict に未保存の編集があります。関数オブジェクトの追加はこのファイルに書き込むため、先に保存するか読み込み直してください。',
    'system/{name} already exists; nothing was written.': 'system/{name} はすでに存在します。何も書き込んでいません。',
    'x y z': 'x y z',
    '{key}: a number is needed.': '{key}: 数値が必要です。',
    '{key}: each line needs three numbers, as x y z.': '{key}: 各行に x y z の 3 つの数値が必要です。',
    '{key}: enter a value.': '{key}: 値を入力してください。',
    '{key}: names only — letters, digits and _ . : + -.': '{key}: 名前のみ — 英数字と _ . : + - が使えます。',
    '{key}: replace the <…> placeholder with a value.': '{key}: <…> の部分を値に置き換えてください。',
    '{key}: this value cannot be written.': '{key}: この値は書き込めません。',
    '{key}: three numbers are needed, as x y z.': '{key}: x y z の 3 つの数値が必要です。',
    "▾ lists this case's fields.": '▾ でこのケースのフィールドを選べます。',
    "▾ lists this case's patches.": '▾ でこのケースのパッチを選べます。',
    "Not patches of this case's mesh: {names}. Fine for a patch group; otherwise pick from ▾ before running.": "このケースのメッシュにないパッチ: {names}。パッチグループなら問題ありません。そうでなければ、実行前に ▾ から選んでください。",
    'Added function object {name}: system/{name}, and #includeFunc {name} in controlDict. It runs with the solver; for existing results, run {tool} -func {name}.': '関数オブジェクト {name} を追加しました: system/{name} と controlDict の #includeFunc {name}。ソルバーと一緒に実行されます。既存の結果に対しては {tool} -func {name} を実行してください。',
    'Also run it on the latest existing results now:  {command}': '既存の最新の結果にもすぐ実行する:  {command}',
    'Applies the function object to the latest results that already exist, in the Terminal tab — through the solver when the function needs its models (forces, yPlus, …). It runs with the solver from now on either way.': 'すでにある最新の結果に、Terminal タブで関数オブジェクトを適用します。関数がモデルを必要とする場合（forces、yPlus など）はソルバーを通して実行します。どちらの場合も、今後はソルバーと一緒に実行されます。',
    'Cutting planes — one per line: name  px py pz  nx ny nz': '切断面 — 1 行に 1 つ: 名前  px py pz  nx ny nz',
    'Other surfaces, as written — delete those this case does not have:': 'その他の面（書かれたまま）— このケースにないものは削除してください:',
    'midPlane  0 0 0.005  0 0 1': 'midPlane  0 0 0.005  0 0 1',
    'running postProcess': 'postProcess を実行する',
    '{key}: each plane line needs a name and six numbers: name  px py pz  nx ny nz.': '{key}: 各行に名前と 6 つの数値が必要です: 名前  px py pz  nx ny nz。',
    '(controlDict names no solver to run it through — untick “Run through the solver”)': '（controlDict にソルバーの指定がないため、ソルバーを通して実行できません —「ソルバーを通して実行」のチェックを外してください）',
    '(enter a function name, e.g. probes or mag(U))': '（関数名を入力してください。例: probes、mag(U)）',
    '(every function in controlDict)': '（controlDict のすべての関数）',
    'Function:': '関数:',
    "Functions such as yPlus, wallShearStress and forces need the solver's turbulence and transport models. Run plainly, they finish without error yet calculate nothing (“Unable to find turbulence model in the database”).": 'yPlus、wallShearStress、forces などの関数はソルバーの乱流モデルと輸送モデルを必要とします。そのまま実行するとエラーなく終了しますが、何も計算されません（「Unable to find turbulence model in the database」）。',
    "Run function objects on results that already exist — the case's own, or one-offs such as mag(U) or yPlus — in the terminal panel, through the solver where a function needs it": 'すでにある結果に関数オブジェクトを実行します — ケース自身のもの、または mag(U) や yPlus のような単発のもの。ターミナルパネルで実行し、必要な関数はソルバーを通して実行します',
    'Run postProcess': 'postProcess の実行',
    'Run postProcess with this…': 'これで postProcess を実行…',
    'Run postProcess…': 'Run postProcess…',
    'Run through the solver  ({via})': 'ソルバーを通して実行  ({via})',
    'Some files have unsaved edits. postProcess reads them from disk — save first for a changed function object to count.': '未保存の編集があるファイルがあります。postProcess はディスクから読むため、変更した関数オブジェクトを反映させるには先に保存してください。',
    "The case's own function objects come first, then common ones OpenFOAM runs straight from its templates. Type any other name, with arguments if it takes them, e.g. mag(p).": 'ケース自身の関数オブジェクトが先に、続いて OpenFOAM がテンプレートから直接実行できるよく使うものが並びます。その他の名前も入力でき、引数を取るものは引数付きで書きます（例: mag(p)）。',
    'This case has no results yet: postProcess works on time directories a run has written. Function objects in controlDict run with the solver anyway.': 'このケースにはまだ結果がありません。postProcess は計算が書き出した時間ディレクトリに対して動作します。controlDict の関数オブジェクトはいずれにせよソルバーと一緒に実行されます。',
    'Latest time only': '最新の時刻のみ',
    'Times to process': '処理する時刻',
    'Leave out the 0/ directory': '0/ ディレクトリを除く',
    'Fields to load': '読み込むフィールド',
    'Every function in controlDict at once needs it too: plain postProcess then loads no fields, and each sampling function reports “Cannot find registered field” and writes nothing.': 'controlDict のすべての関数を一度に実行する場合も必要です。そのままの postProcess はフィールドを何も読み込まないため、サンプリングの関数はどれも「Cannot find registered field」と出して何も書き出しません。',
    'Placed at the centre of the mesh (from blockMeshDict).': 'メッシュの中心に置きました（blockMeshDict から）。',
    "Along the mesh's longest direction, through its centre (from blockMeshDict).": 'メッシュの中心を通り、最も長い方向に沿っています（blockMeshDict から）。',
    "Through the centre of the mesh, across its thinnest direction (from blockMeshDict) — a 2-D case's mid-plane.": 'メッシュの中心を通り、最も薄い方向に垂直です（blockMeshDict から）— 2 次元ケースの中央面です。',
    'Moved to the centre of the mesh (from blockMeshDict).': 'メッシュの中心に移しました（blockMeshDict から）。',
    "This is snappyHexMesh's background box: check the 3-D view that it is in the fluid, not inside a solid body.": 'これは snappyHexMesh の背景ボックスです。固体の中ではなく流体の中にあるか、3D ビューで確認してください。',
    "Background runs continue": "バックグラウンド実行は続きます",
    "Don't remind me again": "今後は表示しない",
    "{name} in {case} (pid {pid})": "{case} の {name}（pid {pid}）",
    "Still running in the background, and it keeps going after FoDE closes:":
        "次の実行はバックグラウンドで動作中で、FoDE を閉じても続きます:",
    "To check on a run or stop it, open its case in FoDE again: a "
    "badge beside the case name shows the run.":
        "実行の確認や停止は、そのケースを FoDE で再び開いて行います。"
        "ケース名の横にバッジで実行が表示されます。",
    "Shutting down or logging out of the computer ends it.":
        "コンピューターをシャットダウンするかログアウトすると、実行は終了します。",
    "● {name} running in background": "● {name} をバックグラウンド実行中",
    "■ Stopping {name}…": "■ {name} を停止中…",
    "{name} running": "{name} 実行中",
    "stopping {name}": "{name} 停止中",
    "{name} (pid {pid}) is running in the background in this case, "
    "writing {log}; it keeps going if FoDE closes. Click to stop "
    "it or view its log summary.":
        "{name}（pid {pid}）がこのケースでバックグラウンド実行中で、{log} に書き込んでいます。"
        "FoDE を閉じても続きます。クリックすると停止やログの要約表示ができます。",
    "Decomposed (collated): {n} processors": "分割済み（collated）: {n} プロセッサ",
    "Decomposed: 1 processor": "分割済み: 1 プロセッサ",
    "Decomposed: {n} processors": "分割済み: {n} プロセッサ",
    "Not reconstructed yet: {times} — decomposePar -force would delete them.":
        "未再構築: {times} — decomposePar -force を実行すると削除されます。",
    "Right-click for reconstructPar or deleting processor*.":
        "右クリックで reconstructPar や processor* の削除を実行できます。",
    "Running in background: {name} (pid {pid})": "バックグラウンド実行中: {name}（pid {pid}）",
    "Started with Keep running after FoDE closes; writes {log}. Right-click "
    "to stop it or view the log summary.":
        "「FoDE を閉じても実行を続ける」で開始した実行です。{log} に書き込みます。"
        "右クリックで停止やログの要約表示ができます。",
    "Stopping {name} (pid {pid}) — requested {at}": "{name} を停止中（pid {pid}）— {at} に要求",
    "The background run": "バックグラウンド実行",
    "Times in processor*: {times}": "processor* の時刻: {times}",
    "none": "なし",
    "stopAt in controlDict is back to {value}.": "controlDict の stopAt を {value} に戻しました。",
    "stopAt in controlDict was changed while the run stopped, so FoDE left "
    "it as it is.":
        "停止の間に controlDict の stopAt が変更されたため、FoDE はそのままにしました。",
    "stopAt writeNow is set: the solver stops after writing its current "
    "time step, which can take as long as one step.":
        "stopAt writeNow を設定済みです。ソルバーは現在の時間ステップを書き出してから"
        "停止します。最大で 1 ステップ分の時間がかかります。",
    "{name} ended without finishing cleanly: its log has no final End line, "
    "so it may have crashed or been killed, and the last time written ({t}) "
    "may be incomplete. Check {log}.":
        "{name} は正常に終了しませんでした。ログの最後に End の行がないため、"
        "異常終了したか強制終了された可能性があり、最後に書き出された時刻（{t}）は"
        "不完全かもしれません。{log} を確認してください。",
    "{name} ended without finishing cleanly: its log has no final "
    "End line, so it may have crashed or been killed. No time "
    "directory was written. Check {log}.":
        "{name} は正常に終了しませんでした。ログの最後に End の行がないため、"
        "異常終了したか強制終了された可能性があります。時間ディレクトリは"
        "書き出されていません。{log} を確認してください。",
    "{name} has finished in the background; its output is in {log}.":
        "{name} のバックグラウンド実行が終了しました。出力は {log} にあります。",
    "{name} has stopped. Last time written: {t}.":
        "{name} が停止しました。最後に書き出された時刻: {t}。",
    "{name} has stopped. No time directory was written.":
        "{name} が停止しました。時間ディレクトリは書き出されていません。",
    "Background run in progress": "バックグラウンド実行中",
    "Keep running after FoDE closes (run in the background)":
        "FoDE を閉じても実行を続ける（バックグラウンドで実行）",
    "No background run": "バックグラウンド実行はありません",
    "No background run started from FoDE is going in this case.":
        "このケースでは、FoDE から開始したバックグラウンド実行は動いていません。",
    "The output goes straight to the log; the Terminal tab follows "
    "it, and Ctrl+C there stops only the following, not the run. "
    "Edits saved to controlDict, fvSchemes or fvSolution while it "
    "runs take effect in it. Stop it with Tools > Stop Background "
    "Run, which makes the solver write the current time first.":
        "出力はログに直接書かれます。Terminal タブはそれを追って表示し、そこでの"
        "Ctrl+C は表示を止めるだけで、実行は止めません。実行中に controlDict、"
        "fvSchemes、fvSolution へ保存した編集は、その実行に反映されます。止めるには "
        "Tools > Stop Background Run を使います。ソルバーは先に現在の時刻を書き出します。",
    "controlDict has stopAt {value}, so the solver will stop "
    "right after it starts — set it back (usually endTime) first.":
        "controlDict の stopAt が {value} のため、ソルバーは開始直後に停止します — "
        "先に元の値（通常は endTime）に戻してください。",
    "controlDict sets runTimeModifiable off, so the running "
    "solver never re-reads it and cannot be asked to stop. "
    "To end it anyway, run kill -- -{pid} in a terminal (the "
    "minus before the pid ends the whole run, mpirun and "
    "solver included) — the current time step is then lost.":
        "controlDict で runTimeModifiable がオフのため、実行中のソルバーは"
        "これを読み直さず、停止を求めることができません。それでも終了するには、"
        "ターミナルで kill -- -{pid} を実行してください（pid の前のマイナスで、"
        "mpirun やソルバーを含む実行全体が終了します）— その場合、現在の時間ステップは失われます。",
    "system/controlDict has unsaved edits. Save or reload it "
    "first, so the stop request and your edits do not "
    "overwrite each other.":
        "system/controlDict に未保存の編集があります。停止の要求と編集が互いを"
        "上書きしないよう、先に保存するか読み込み直してください。",
    "{name} is running in the background in this case (pid "
    "{pid}). Wait for it to finish before {what}, or stop it "
    "with Tools > Stop Background Run.":
        "{name} がこのケースでバックグラウンド実行中です（pid {pid}）。"
        "{what}前に終了を待つか、Tools > Stop Background Run で停止してください。",
    "Checking {path}…": "{path} を確認しています…",
    "Stopped before anything was deleted.": "何も削除しないうちに停止しました。",
    "Deletion stopped": "削除を停止しました",
    "Stopped after {done} of {total} directories. Everything "
    "deleted so far also exists at the case root, and nothing "
    "else was changed; run the action again to finish.":
        "{total} 個のディレクトリのうち {done} 個を削除した時点で停止しました。"
        "ここまでに削除したものはすべてケースルートにも存在し、ほかには何も"
        "変更していません。最後まで削除するには、もう一度この操作を実行してください。",
    "Deleting everything would lose data that exists nowhere else:":
        "すべて削除すると、ほかのどこにもないデータが失われます:",
    "The case root has a later time ({root}) than the processors "
    "({t}), so keeping {t} would leave a restart point older than "
    "the case.":
        "ケースルートには processor 側（{t}）より新しい時刻（{root}）があるため、"
        "{t} を残してもケースより古い再開点になります。",
    "Deleted the processor* time directories except {t} ({size}).":
        "processor* の時間ディレクトリを {t} 以外削除しました（{size}）。",
    "Delete processor* directories": "processor* ディレクトリの削除",
    "Some directories could not be deleted:\n{errors}":
        "削除できなかったディレクトリがあります:\n{errors}",
    "Deleted {n} processor* directories ({size}).":
        "processor* ディレクトリを {n} 個削除しました（{size}）。",
    "the data is in collated format (processorsN), which FoDE "
    "cannot check — delete it by hand if you are sure":
        "データが collated 形式（processorsN）のため FoDE では確認できません — "
        "確信がある場合は手作業で削除してください",
    "time {t} exists only in processor*": "時刻 {t} は processor* にしかありません",
    "{dirs} is not inside the case directory (a link) — FoDE deletes "
    "only inside the case; delete it by hand if you are sure":
        "{dirs} はケースディレクトリの中にありません（リンク）— FoDE はケース内だけを削除します。"
        "確信がある場合は手作業で削除してください",
    "time {t}: {files} exist only in processor*":
        "時刻 {t}: {files} は processor* にしかありません",
    "time {t}: {files} at the case root are older than the copies in "
    "processor* — they are from an earlier run, not these results; "
    "run reconstructPar -time {t} again":
        "時刻 {t}: ケースルートの {files} は processor* 内のコピーより古く、"
        "これらの結果ではなく以前の実行のものです — reconstructPar -time {t} をもう一度実行してください",
    "the mesh exists only in processor* — run reconstructParMesh first":
        "メッシュが processor* にしかありません — 先に reconstructParMesh を実行してください",
    "the case-root mesh has {root} cells but the processors have "
    "{procs} — run reconstructParMesh first":
        "ケースルートのメッシュは {root} セルですが、processor 側は {procs} セルです — "
        "先に reconstructParMesh を実行してください",
    "sets {sets} exist only in processor*": "セット {sets} は processor* にしかありません",
    "the meshes' cell counts could not be read, so they cannot be compared":
        "メッシュのセル数を読み取れないため、比較できません",
    "Only reconstruct times not already at the case root":
        "ケースルートにまだない時刻だけを再構築",
    "Reconstruct the latest time only": "最新の時刻のみ再構築",
    "Times to reconstruct": "再構築する時刻",
    "Fields to reconstruct": "再構築するフィールド",
    "Include the 0/ directory": "0/ ディレクトリも含める",
    "e.g. 0.5:1 or 0.1,0.2": "例: 0.5:1 または 0.1,0.2",
    "e.g. (U p)": "例: (U p)",
    "Switching the terminal mode": "ターミナルモードを切り替える",
    "Keep it as {log}.": "名前を変えて残す: {log}.",
    "Overwrite it": "上書きする",
    "(enter a suffix for the kept log: letters, digits, _ . - only, "
    "not starting with .)":
        "（残すログのサフィックスを入力してください: 英数字と _ . - のみ、"
        "先頭に . は不可）",
    "({log} already exists — choose another suffix so it is not "
    "overwritten)":
        "（{log} はすでに存在します — 上書きしないよう別のサフィックスを"
        "指定してください）",
    "The processor* directories hold results that have not been "
    "reconstructed: {times}. -force deletes them for good — run "
    "Tools > Run reconstructPar… first to keep them.":
        "processor* ディレクトリに、まだ再構築されていない結果があります: "
        "{times}。-force を付けるとこれらは完全に削除されます — 残すには先に "
        "Tools > Run reconstructPar… を実行してください。",
    "decomposeParDict asks for {wanted} subdomains but the case "
    "is decomposed into {count}, so a parallel run would stop "
    "at startup — re-run decomposePar.":
        "decomposeParDict は {wanted} 分割を指定していますが、ケースは {count} "
        "に分割されているため、並列実行は起動時に停止します — "
        "decomposePar を再実行してください。",
    "{dirs} changed after the case was decomposed. A parallel "
    "run reads processor*/, not these, so it would not see the "
    "changes — re-run decomposePar first.":
        "{dirs} はケースの分割後に変更されています。並列実行はこれらではなく "
        "processor*/ を読むため、変更が反映されません — 先に decomposePar を"
        "再実行してください。",
    "Some files could not be saved, so the solver was not "
    "started.":
        "保存できなかったファイルがあるため、ソルバーを開始しませんでした。",

    # ── Allrun / Allclean / clean case (Tools menu) ───────────────────────────
    "Run Allrun Script": "Allrun スクリプトを実行",
    "Send './Allrun' to the terminal panel — runs the case's full "
    "workflow, including the solver":
        "'./Allrun' をターミナルパネルに送信します — ソルバーを含む"
        "ケースの全ワークフローを実行します",
    "Run Allclean Script": "Allclean スクリプトを実行",
    "Send './Allclean' to the terminal panel to clean the case":
        "'./Allclean' をターミナルパネルに送信してケースをクリーンします",
    "Clean Case (foamCleanTutorials)": "ケースをクリーン (foamCleanTutorials)",
    "Clean the case with foamCleanTutorials; runs ./Allclean "
    "when the case has one":
        "foamCleanTutorials でケースをクリーンします。ケースに ./Allclean が"
        "あればそれを実行します",
    "No Allrun script": "Allrun スクリプトがありません",
    "This case has no Allrun script to run.":
        "このケースには実行する Allrun スクリプトがありません。",
    "No Allclean script": "Allclean スクリプトがありません",
    "This case has no Allclean script to run.":
        "このケースには実行する Allclean スクリプトがありません。",
    "Case already run?": "ケースは実行済みですか?",
    "This case already has log files: {logs}.\n"
    "OpenFOAM's Allrun helpers skip any step whose log.* file "
    "exists, so those steps will not re-run.\n"
    "Clean the case first to re-run the whole workflow?":
        "このケースには既にログファイルがあります: {logs}\n"
        "OpenFOAM の Allrun ヘルパーは log.* ファイルが存在するステップを"
        "スキップするため、それらのステップは再実行されません。\n"
        "先にケースをクリーンして、ワークフロー全体を再実行しますか?",
    "Clean, then run": "クリーンしてから実行",
    "Run anyway": "そのまま実行",
    "setFields modifies the field files in 0/ in place, so re-running "
    "it on already-set fields compounds the values.":
        "setFields は 0/ の場ファイルを直接書き換えるため、設定済みの場に"
        "対して再実行すると値が重ねて適用されます。",
    "Restore 0/ from 0.orig/ first (start from clean initial fields)":
        "先に 0/ を 0.orig/ から復元する（クリーンな初期場から開始）",
    "This case has no 0.orig/ backup to restore from.":
        "このケースには復元元となる 0.orig/ バックアップがありません。",
    "Run Allrun script?": "Allrun スクリプトを実行しますか?",
    "This runs the case's full workflow, which may include a "
    "long-running solver. In Simple terminal mode a running "
    "job cannot be interrupted. Continue?":
        "ケースの全ワークフローを実行します。長時間かかるソルバーが含まれる"
        "場合があります。Simple ターミナルモードでは実行中のジョブを中断"
        "できません。続行しますか?",
    "Run Allclean script?": "Allclean スクリプトを実行しますか?",
    "This removes the generated mesh, time directories, log files "
    "and other results from the case. Continue?":
        "生成されたメッシュ、時刻ディレクトリ、ログファイルなどの結果を"
        "ケースから削除します。続行しますか?",
    "Clean case?": "ケースをクリーンしますか?",
    "This cleans the case with foamCleanTutorials, removing the "
    "generated mesh, time directories, processor*/ decompositions, "
    "postProcessing/ and log.* files.":
        "foamCleanTutorials でケースをクリーンし、生成されたメッシュ、"
        "時刻ディレクトリ、processor*/ 分割、postProcessing/、log.* ファイルを"
        "削除します。",
    "This case has its own Allclean script, which will be run instead.":
        "このケースには独自の Allclean スクリプトがあり、代わりにそれが実行されます。",
    "0/ will also be removed because 0.orig/ exists "
    "(use 'Restore 0/ from 0.orig' to recreate it).":
        "0.orig/ が存在するため 0/ も削除されます"
        "（'Restore 0/ from 0.orig' で再作成できます）。",
    "Continue?": "続行しますか?",

    # ── Tools > Plot Results… ─────────────────────────────────────────────────
    "Plot Results": "結果をプロット",
    "Plot Results…": "結果をプロット…",
    "Plot what function objects wrote to postProcessing/ and the residuals in solver logs; compare cases, save the plot or export a script that draws it again":
        "関数オブジェクトが postProcessing/ に書き出したデータやソルバーログの残差をプロットします。ケースの比較、プロットの保存、同じプロットを描くスクリプトのエクスポートができます",
    "matplotlib Not Installed": "matplotlib がインストールされていません",
    "Plot Results draws with matplotlib, which is not installed in the Python FoDE runs with.\n\nInstall it with:\npip install matplotlib":
        "Plot Results は matplotlib で描画しますが、FoDE を実行している Python に matplotlib がインストールされていません。\n\n次のコマンドでインストールしてください:\npip install matplotlib",
    "Add Case…": "ケースを追加…",
    "Add another case, to compare its data with this one's": "別のケースを追加して、このケースのデータと比較します",
    "Remove Case": "ケースを外す",
    "Remove the selected case from this window": "選択したケースをこのウィンドウから外します",
    "Reload": "再読み込み",
    "Read the files again, for data written since": "ファイルを読み直して、その後に書き出されたデータを反映します",
    "Sample time:": "サンプル時刻:",
    "Which written time of this sampled line to plot. The Time slider below the plot moves every sampled line together instead.": "このサンプリングラインのどの書き出し時刻をプロットするか。プロットの下の Time のスライダーは、すべてのサンプリングラインをいっしょに動かします。",
    "Latest ({time})": "最新（{time}）",
    "Copy Image": "画像をコピー",
    "Copy the plot to the clipboard as an image": "プロットを画像としてクリップボードにコピーします",
    "Save the plot as PNG, SVG, PDF, …": "プロットを PNG、SVG、PDF などで保存します",
    "Export Script": "スクリプトをエクスポート",
    "Write a script that draws this plot again outside FoDE": "FoDE の外で同じプロットを描くスクリプトを書き出します",
    "Python (matplotlib)…": "Python (matplotlib)…",
    "gnuplot…": "gnuplot…",
    "Plot settings": "プロットの設定",
    "Title:": "タイトル:",
    "Label": "ラベル",
    "Min": "最小",
    "Max": "最大",
    "Tick step": "目盛り間隔",
    "X axis": "X 軸",
    "Y axis": "Y 軸",
    "Log scale": "対数",
    "auto": "自動",
    "Legend": "凡例",
    "Font sizes:": "文字の大きさ:",
    "Auto-refresh": "自動更新",
    "Redraw by itself when a running case writes more, every few seconds": "実行中のケースがデータを書き足すと、数秒ごとに自動で描き直します",
    "updated {time}": "{time} に更新",
    "Time:": "時刻:",
    "Step the sampled lines through their output times, as the animation's frames": "サンプリングラインを出力時刻ごとに進めます（アニメーションの各コマです）",
    "Latest ({n} frames)": "最新（{n} コマ）",
    "Play": "再生",
    " frames/s": " コマ/秒",
    "Save Animation…": "アニメーションを保存…",
    "Save the frames as a GIF, an MP4 video or numbered PNG images": "コマを GIF、MP4 動画、または番号付きの PNG 画像として保存します",
    "Save Animation": "アニメーションを保存",
    "GIF animation": "GIF アニメーション",
    "MP4 video": "MP4 動画",
    "PNG frames, in a new folder": "PNG のコマ（新しいフォルダーに）",
    "MP4 needs ffmpeg, which is not installed.": "MP4 には ffmpeg が必要ですが、インストールされていません。",
    "{path} already exists. Choose another name: the frames go into a new folder.": "{path} はすでにあります。別の名前を選んでください。コマは新しいフォルダーに保存します。",
    "Drawing frames…": "コマを描いています…",
    "Writing the file…": "ファイルを書いています…",
    "Fit to window": "ウィンドウに合わせる",
    "Let the plot fill the window instead of previewing the image's shape and text sizes": "画像の形や文字の大きさをプレビューせず、プロットをウィンドウいっぱいに表示します",
    "The plot is shown as the saved image will look, scaled to fit the window": "プロットは保存する画像の見た目のまま、ウィンドウに収まるよう拡大・縮小して表示しています",
    "Preview at {percent} %": "{percent} % でプレビュー",
    "Title": "タイトル",
    "Axis labels": "軸ラベル",
    "Tick labels": "目盛りの数字",
    "Best": "自動",
    "Upper right": "右上",
    "Upper left": "左上",
    "Lower left": "左下",
    "Lower right": "右下",
    "Right": "右",
    "Center left": "左中央",
    "Center right": "右中央",
    "Lower center": "下中央",
    "Upper center": "上中央",
    "Center": "中央",
    "Outside right": "グラフの右外",
    "Where dragged": "ドラッグした位置",
    "Where the legend goes. You can also drag it on the plot.": "凡例の位置です。プロット上でドラッグして動かすこともできます。",
    "Use Current View": "現在の表示範囲を使う",
    "Copy the ranges you zoomed or panned to into Min and Max": "ズームやパンで表示している範囲を最小・最大に入れます",
    "Automatic Ranges": "範囲を自動に",
    "Clear Min and Max on both axes": "両軸の最小・最大を空にします",
    "Image size:": "画像サイズ:",
    "(no postProcessing data or solver logs)": "（postProcessing のデータもソルバーログもありません）",
    "Initial residuals per time step, from the solver log {name}": "ソルバーログ {name} から読んだ、時間ステップごとの初期残差",
    "Sampled line, written at {n} times: {first} … {last}": "サンプリングライン。{n} 個の時刻で書き出し: {first} … {last}",
    "Time series in {n} restart segments, joined": "時系列。リスタートで分かれた {n} 個のファイルをつないでいます",
    "Time series": "時系列",
    "{what}\nRead from:\n{files}": "{what}\n読み込んだファイル:\n{files}",
    "Open File": "ファイルを開く",
    "Save as CSV…": "CSV として保存…",
    "Step {n}: Save a data set as a table": "ステップ {n}: データセットを表として保存する",
    "Step {n}: Data as a table": "ステップ {n}: 表形式のデータ",
    "Choose {menu}, right-click the data set {name} and choose {item}.": "{menu} を選び、データセット {name} を右クリックして {item} を選びます。",
    "The table holds the data set {name}.": "この表はデータセット {name} の内容です。",
    "Sample time: {time}.": "サンプル時刻: {time}。",
    "Line Settings…": "線の設定…",
    "Line Settings": "線の設定",
    "Transform": "変換",
    "Each value is drawn as (value \u2212 shift) \u00f7 scale. Empty leaves it unchanged. Arithmetic is allowed, e.g. 0.5*1.2*10^2.":
        "各値は (値 \u2212 シフト) \u00f7 スケール として描かれます。空欄なら変えません。"
        "0.5*1.2*10^2 のような計算式も使えます。",
    "Values:": "値:",
    "shift": "シフト",
    "scale": "スケール",
    "Use this transform for every plotted line": "この変換をすべての線に使う",
    "Not a number: use digits, + \u2212 * / ^, brackets and pi. A scale cannot be 0.":
        "数値ではありません。数字、+ \u2212 * / ^、括弧、pi が使えます。スケールに 0 は使えません。",
    "Legend label:": "凡例の文字:",
    "Leave empty for the automatic legend text": "空欄にすると凡例の文字は自動になります",
    "X column:": "X の列:",
    "{name} (default)": "{name}（既定）",
    "Plot Against": "横軸にする列",
    "Plot Data Set Against": "データセットの横軸にする列",
    "Colour:": "色:",
    "Default": "既定",
    "Default ({size} pt)": "既定（{size} pt）",
    "Default (the colour cycle)": "既定（色を順に使う）",
    "Line Colour": "線の色",
    "Line style:": "線種:",
    "Default (solid)": "既定（実線）",
    "Solid": "実線",
    "Dashed": "破線",
    "Dotted": "点線",
    "Dash-dot": "一点鎖線",
    "None (markers only)": "なし（マーカーのみ）",
    "Marker:": "マーカー:",
    "None": "なし",
    "Circle": "円",
    "Square": "四角",
    "Triangle up": "上向き三角",
    "Triangle down": "下向き三角",
    "Diamond": "ひし形",
    "Cross": "バツ",
    "Plus": "プラス",
    "Point": "点",
    "Line width:": "線幅:",
    "Save Settings…": "設定を保存…",
    "Load Settings…": "設定を読み込む…",
    "Save what is plotted and how, to open again later or in another case": "何をどうプロットしたかを保存し、後で、または別のケースで開き直せるようにします",
    "Replace this plot with one saved earlier": "このプロットを、以前に保存したもので置き換えます",
    "Reset Plot Settings": "プロット設定をリセット",
    "Put the title, axes, ranges, legend, fonts and image size back to their defaults. What is plotted stays.": "タイトル、軸、範囲、凡例、フォント、画像サイズを既定値に戻します。プロットする内容はそのままです。",
    "Clear Plot": "プロットをクリア",
    "Untick every column. The cases stay listed, and a line ticked again keeps its line settings.": "すべての列のチェックを外します。ケースは一覧に残り、もう一度チェックした線は線の設定を保ちます。",
    "Save Plot Settings": "プロットの設定を保存",
    "Load Plot Settings": "プロットの設定を読み込む",
    "Cannot Load": "読み込めません",
    "Could not load plot settings from {path}:\n{error}": "{path} からプロットの設定を読み込めませんでした:\n{error}",
    "Plot Loaded": "プロットを読み込みました",
    "These lines were not found and are not plotted:\n{lines}": "次の線は見つからなかったため、プロットしていません:\n{lines}",
    "Export Data…": "データを書き出す…",
    "Save the plotted lines as a CSV with headings, and a note of where they came from": "プロット中の線を見出し付きの CSV として保存し、出どころを記した説明ファイルを添えます",
    "Export Plotted Data": "プロット中のデータを書き出す",
    "Copy as Table": "表としてコピー",
    "Save Data as CSV": "データを CSV として保存",
    "CSV files": "CSV ファイル",
    "Cannot Read": "読み込めません",
    "Could not read {name}:\n{error}": "{name} を読み込めませんでした:\n{error}",
    "{path} already exists: the note of an earlier export.\nReplace it?": "{path} はすでにあります（以前のエクスポートの説明ファイル）。\n置き換えますか?",
    "{path} already exists, and FoDE did not write it.\nReplace it with this export's note?": "{path} はすでにあり、FoDE が書いたものではありません。\nこのエクスポートの説明ファイルで置き換えますか?",
    "Not Saved": "保存しませんでした",
    "{path} is one of the data files this window plots.": "{path} は、このウィンドウでプロットしているデータファイルです。",
    "{path} is inside a directory of the case that OpenFOAM reads or writes (system, constant, postProcessing, a time or processor directory).": "{path} は、OpenFOAM が読み書きするケースのディレクトリ（system、constant、postProcessing、時刻ディレクトリ、processor ディレクトリ）の中にあります。",
    "{path} is a log, script or other file of the case's own.": "{path} は、ケース自身のログやスクリプトなどのファイルです。",
    "Plot Results does not write among a case's files. Save at the case's top level, in a folder of your own, or outside the case.": "Plot Results はケースのファイルの中には書き込みません。ケースの最上位、自分で作ったフォルダー、またはケースの外に保存してください。",
    "Show in Folder": "フォルダーを開く",
    "Read the file again, for data written since": "ファイルを読み直して、その後に書き込まれたデータを表示します",
    "Cannot read this file: {error}": "このファイルを読めません: {error}",
    "This file is {size} MB, too large to show whole: shown are its first {lines} lines and its last {tail} MB. Show in Folder opens it elsewhere.": "このファイルは {size} MB あり、全体を表示するには大きすぎます。最初の {lines} 行と最後の {tail} MB を表示しています。全体は Show in Folder から別のアプリで開いてください。",
    "… {size} MB not shown …": "… {size} MB 省略 …",
    "Cannot read: {error}": "読み込めません: {error}",
    "(no numeric columns)": "（数値の列がありません）",
    "Plot This Column in Every Case": "この列をすべてのケースでプロット",
    "Remove This Column from Every Case": "この列をすべてのケースから外す",
    "Add Case to Plot": "プロットするケースを追加",
    "Cannot draw this plot: {error}": "このプロットは描けません: {error}",
    "Open a case, or add one with Add Case…": "ケースを開くか、「ケースを追加…」で追加してください",
    "Expand a data set and tick its columns to plot them.": "データを展開し、プロットする列にチェックを入れてください。",
    "No longer found, not drawn: {names}": "見つからなくなったため描画していません: {names}",
    "Save Plot as Image": "プロットを画像として保存",
    "Image files - PNG, SVG, PDF, JPEG, EPS, TIFF": "画像ファイル - PNG, SVG, PDF, JPEG, EPS, TIFF",
    "Could not write {path}:\n{error}": "{path} に書き込めませんでした:\n{error}",
    "Export Python Script": "Python スクリプトをエクスポート",
    "Python scripts": "Python スクリプト",
    "Export gnuplot Script": "gnuplot スクリプトをエクスポート",
    "gnuplot scripts": "gnuplot スクリプト",

    # ── export STL dialog ─────────────────────────────────────────────────────
    "Export Shapes as STL": "形状を STL としてエクスポート",
    "Choose which shapes to save as STL files:": "STL ファイルとして保存する形状を選択してください:",
    "Output folder:": "出力フォルダ:",
    "Select Output Folder": "出力フォルダを選択",
    "Export": "エクスポート",
    "{n} file(s) written to {dir}.": "{dir} に {n} 件のファイルを書き出しました。",
    "Skipped (no drawable geometry): {names}": "スキップ（描画可能な形状なし）: {names}",
    "Failed: {names}": "失敗: {names}",

    # ── file deletion / tree apply-text-to-tree (mixins) ──────────────────────
    "Delete <b>{name}</b> from disk?": "<b>{name}</b> をディスクから削除しますか？",
    "Could not apply the field value.": "フィールド値を適用できませんでした。",
    "Parsed and tree updated — 1 unrecognized entry":
        "解析してツリーを更新しました — 1 件の未認識エントリ",
    "Parsed and tree updated — {n} unrecognized entries":
        "解析してツリーを更新しました — {n} 件の未認識エントリ",
    "Tree update failed.\n\n{e}\n\nText editor contents are kept as-is. "
    "You can continue editing and try again.":
        "ツリーの更新に失敗しました。\n\n{e}\n\nテキストエディタの内容はそのまま保持されます。"
        "編集を続けて再試行できます。",

    # ── simple terminal widget ────────────────────────────────────────────────
    "Enter command and press Enter": "コマンドを入力して Enter キーを押してください",

    # ── case navigator / case browser ─────────────────────────────────────────
    # Left-column tab labels and the browser window.
    "Files": "ファイル",
    "Cases": "ケース",
    "Case Browser": "ケースブラウザ",
    "Case Browser…": "ケースブラウザ…",
    # "Browse…" is already translated above, for the extra-directory picker.
    "Open the full Case Browser window": "ケースブラウザウィンドウを開きます",
    "Go to the parent folder": "親フォルダへ移動します",
    "Rescan this folder from disk": "このフォルダをディスクから再読み込みします",
    "Up": "上へ",
    "Home": "ホーム",
    "Compare": "比較",
    # Row tooltips.
    "OpenFOAM case": "OpenFOAM ケース",
    "{n} time directories": "時刻ディレクトリ {n} 個",
    "{n} cells": "{n} セル",
    "{path}\nNot readable.": "{path}\n読み取れません。",
    # Context-menu and action-row items.
    "Open Folder": "フォルダを開く",
    "Show Subfolders": "サブフォルダを表示",
    "Rename": "名前の変更",
    "Rename…": "名前の変更…",
    "Move…": "移動…",
    "Delete…": "削除…",
    "Duplicate…": "複製…",
    "New Folder": "新規フォルダ",
    "New Folder…": "新規フォルダ…",
    # Prompts.
    "New name:": "新しい名前:",
    "New folder name (in {dir}):": "新しいフォルダ名 ({dir} 内):",
    "Move '{name}' Into": "'{name}' の移動先",
    # Refusals (services/case_fs_ops.py Refusal codes, translated in
    # ui/case_navigation.py).
    "'{name}' already exists there.": "'{name}' は既に存在します。",
    "'{name}' is not a folder.": "'{name}' はフォルダではありません。",
    "'{name}' no longer exists.": "'{name}' は既に存在しません。",
    "'{name}' is protected and cannot be changed from here.":
        "'{name}' は保護されているため、ここからは変更できません。",
    "A folder cannot be moved or copied into itself.":
        "フォルダを自身の中へ移動またはコピーすることはできません。",
    "A name cannot contain a path separator.": "名前にパス区切り文字は使用できません。",
    "A name cannot point outside its own folder.":
        "名前で自身のフォルダの外を指すことはできません。",
    "The source and the destination are the same folder.":
        "移動元と移動先が同じフォルダです。",
    "Enter a name.": "名前を入力してください。",
    "Permission denied.": "アクセスが拒否されました。",
    # Confirmations.
    "Move Folder": "フォルダの移動",
    "Move <b>{name}</b> to a new location?": "<b>{name}</b> を別の場所へ移動しますか?",
    "From: {src}\nTo:   {dst}": "移動元: {src}\n移動先: {dst}",
    "The destination is on a different filesystem, so this is a copy "
    "followed by a delete and may take a while.":
        "移動先が別のファイルシステム上にあるため、コピーしてから削除する処理になり、"
        "時間がかかる場合があります。",
    "Delete Folder": "フォルダの削除",
    "Delete <b>{name}</b>?": "<b>{name}</b> を削除しますか?",
    "Everything inside it goes to the trash too.":
        "中身もすべてゴミ箱へ移動されます。",
    "This is a symbolic link. Only the link will be removed; "
    "its target is not affected.":
        "これはシンボリックリンクです。リンクのみが削除され、リンク先には影響しません。",
    "Move": "移動",
    "Move to Trash": "ゴミ箱へ移動",
    # The open case.
    "Case Is Open": "ケースを開いています",
    "The open case is about to be renamed. It will be reloaded afterwards.":
        "開いているケースの名前を変更します。変更後に再読み込みされます。",
    "This case is currently open. It will be reloaded at its new location.":
        "このケースは現在開いています。移動先で再読み込みされます。",
    "This case is currently open. It will be closed.":
        "このケースは現在開いています。ケースは閉じられます。",
    "This folder contains the case that is currently open. Close the case first.":
        "このフォルダには現在開いているケースが含まれています。先にケースを閉じてください。",
    "The open case directory is no longer on disk.":
        "開いているケースのディレクトリがディスク上に見つかりません。",
    # Errors.
    "Create Folder Error": "フォルダ作成エラー",
    "Could not create folder:\n{e}": "フォルダを作成できませんでした:\n{e}",
    "Could not delete folder:\n{e}": "フォルダを削除できませんでした:\n{e}",
    "Move Failed": "移動に失敗しました",
    "The move did not complete:\n{e}\n\n"
    "The original is unchanged at:\n{src}\n"
    "An incomplete copy may exist at:\n{dst}":
        "移動が完了しませんでした:\n{e}\n\n"
        "移動元は変更されていません:\n{src}\n"
        "移動先に不完全なコピーが残っている可能性があります:\n{dst}",
    "Could Not Move to Trash": "ゴミ箱へ移動できませんでした",
    "<b>{name}</b> could not be moved to the trash.":
        "<b>{name}</b> をゴミ箱へ移動できませんでした。",
    "Reason: {reason}\n\nDeleting permanently cannot be undone.":
        "理由: {reason}\n\n完全に削除すると元に戻せません。",
    "Delete Permanently": "完全に削除",
    # Status bar.
    "Created {name}": "{name} を作成しました",
    "Renamed to {name}": "{name} に名前を変更しました",
    "Moved {name}": "{name} を移動しました",
    "Moved to trash: {name}": "ゴミ箱へ移動しました: {name}",

    # ── foamMonitor, log summary, keyword generation and key status ──────────
    # The tool's own name stays Latin, as blockMesh/snappyHexMesh do above, and so
    # do its command-line flags: both appear verbatim in what the user types.
    "foamMonitor": "foamMonitor",
    "foamMonitor…": "foamMonitor…",
    "■ foamMonitor": "■ foamMonitor",
    "foamMonitor error": "foamMonitor エラー",
    "foamMonitor not found": "foamMonitor が見つかりません",
    "foamMonitor could not be found on PATH.": "foamMonitor が PATH 上に見つかりませんでした。",
    "foamMonitor not started": "foamMonitor を起動しませんでした",
    "The file's path contains a quote, a backquote, a backslash or a control character.":
        "ファイルのパスに、引用符・バッククォート・バックスラッシュ・制御文字のいずれかが含まれています。",
    "The file's column headings (its last # line) contain a quote, "
    "a backquote, a backslash or a control character.":
        "ファイルの列見出し (最後の # 行) に、引用符・バッククォート・バックスラッシュ・制御文字のいずれかが含まれています。",
    "foamMonitor would pass that text to gnuplot as commands, so it was not started.":
        "foamMonitor はその文字列をコマンドとして gnuplot に渡してしまうため、起動しませんでした。",
    "Click to stop foamMonitor and close the gnuplot window":
        "クリックすると foamMonitor を停止し、gnuplot のウィンドウを閉じます",
    "Select file to monitor": "監視するファイルを選択",
    "Refresh (-r):": "更新間隔 (-r):",
    "Idle timeout (-i):": "アイドルタイムアウト (-i):",
    "Grid  (-g)": "グリッド  (-g)",
    "Log scale  (-l)": "対数軸  (-l)",
    "Additional options (e.g. -y [0:1])": "追加オプション（例: -y [0:1]）",
    "e.g. log.icoFoam or postProcessing/residuals/0/residuals.dat":
        "例: log.icoFoam、postProcessing/residuals/0/residuals.dat",
    "Launch": "起動",
    "View Log Summary": "ログ要約を表示",
    "Summary": "要約",
    "Raw Log": "生ログ",
    "Log file:": "ログファイル:",
    "Select log file": "ログファイルを選択",
    "Select a log file to summarize.": "要約するログファイルを選択してください。",
    "Generate OpenFOAM Keywords": "OpenFOAM キーワードを生成",
    "Generate": "生成",
    "Cancelling …": "キャンセルしています …",
    "Key Status": "キーの状態",
    "Formerly {0}.": "旧称 {0}。",
    "Historical name — OpenFOAM reads '{0}'{1}.": "旧称 — OpenFOAM は '{0}' を読みます{1}。",
    "Has no effect — OpenFOAM reads '{0}' instead.": "効果がありません — OpenFOAM は代わりに '{0}' を読みます。",
    "Has no effect — no OpenFOAM reader consumes this entry.": "効果がありません — この項目を読む OpenFOAM のリーダは存在しません。",
    "Extra:": "追加:",
    "Refresh file list from disk": "ディスクからファイル一覧を再読み込み",
    "File not found": "ファイルが見つかりません",
    "File not found:": "ファイルが見つかりません:",
    "Could not create file:\n{e}": "ファイルを作成できませんでした:\n{e}",
    "Could not read file: {error}": "ファイルを読み込めませんでした: {error}",
    "Save As — Partial Failure": "名前を付けて保存 — 一部失敗",
    'Cannot copy the case to:\n{dest}\n\n{reason}': 'ケースを次の場所にコピーできません:\n{dest}\n\n{reason}',
    'Not copied — these lead outside the case directory:\n{files}': 'コピーしませんでした — 次のファイルはケースディレクトリの外を指しています:\n{files}',
    "Not deleted — '{group}/' is not a directory inside the case.": "削除しませんでした — '{group}/' はケース内のディレクトリではありません。",
    'Not deleted — {name} is not inside the case directory.': '削除しませんでした — {name} はケースディレクトリ内にありません。',
    "Not duplicated — '{src}/' or '{dst}/' is not inside the case directory, or '{dst}/' already exists.": "複製しませんでした — '{src}/' か '{dst}/' がケースディレクトリ内にないか、'{dst}/' がすでにあります。",
    'Not written — {name} leads outside the case directory.': '書き込みませんでした — {name} はケースディレクトリの外を指しています。',
    'Replace the link {rel} with a copy of the file it points to?\n\n{target}\n\nThat file is not changed.': 'リンク {rel} を、リンク先ファイルのコピーで置き換えますか?\n\n{target}\n\nリンク先のファイルは変更しません。',
    'Saved as new case, with omissions: {dest}': '新しいケースとして保存しました（一部を除く）: {dest}',
    'The case being copied cannot be read.': 'コピー元のケースを読み取れません。',
    'The destination contains the case being copied.': 'コピー先がコピー元のケースを含んでいます。',
    'The destination is a symbolic link.': 'コピー先がシンボリックリンクです。',
    'The destination is inside the case being copied.': 'コピー先がコピー元のケースの中にあります。',
    'The destination is the case being copied.': 'コピー先がコピー元のケースそのものです。',
    "The destination's parent folder does not exist.": 'コピー先の親フォルダーがありません。',
    'leads outside the case directory': 'ケースディレクトリの外を指しています',
    '{file} is a symbolic link; not written': '{file} はシンボリックリンクのため書き込みませんでした',
    'Read-only, left unchanged: {files}.': '読み取り専用のため変更していません: {files}。',
    'leads outside the new case directory': '新しいケースディレクトリの外を指しています',
    'not inside the case directory': 'ケースディレクトリ内にありません',
    'not part of the case': 'ケースに含まれていません',
    'system/ or its controlDict leads outside the case directory; nothing was written.': 'system/ またはその controlDict がケースディレクトリの外を指しているため、何も書き込みませんでした。',

    # ── Lesson Recording ──────────────────────────────────────────────────────
    '(Shortened: the rest is not shown.)': '（省略：残りは表示していません。）',
    '> {description}': '> {description}',
    '> {description} (default: `{default}`)': '> {description}（既定値: `{default}`）',
    '> ⚠ `{file}` was edited outside FoDE, before step {next} — no screenshot.': '> ⚠ `{file}` は FoDE の外で、ステップ {next} より前に編集されました — スクリーンショットはありません。',
    '> ⚠ `{file}` was edited outside FoDE, between step {prev} and step {next} — no screenshot.': '> ⚠ `{file}` は FoDE の外で、ステップ {prev} とステップ {next} の間に編集されました — スクリーンショットはありません。',
    'Add Note': 'メモを追加',
    'Add Note…': 'メモを追加…',
    'Add `{key}` with the value `{new}`.': '`{key}` を追加し、値を `{new}` にします。',
    'Add the entry `{key}`:': 'エントリ `{key}` を追加します。',
    'After:': '変更後:',
    'Before:': '変更前:',
    'Change `{key}` from `{old}` to `{new}`.': '`{key}` を `{old}` から `{new}` に変更します。',
    'Change the entry `{key}`:': 'エントリ `{key}` を次のように変更します。',
    "Choose another folder: the guide cannot be written into the case's own system, constant, time or processor folders, or over its files.": '別のフォルダを選んでください。ガイドはケース自身の system・constant・時刻・processor フォルダや、そのファイルの上には書き込めません。',
    'Choose another folder: the guide cannot be written into the recording itself.': '別のフォルダを選んでください。ガイドは記録そのものの中には書き込めません。',
    'Choose another folder: this one is protected.': '別のフォルダを選んでください。このフォルダは保護されています。',
    'Continue': '続ける',
    'Could not start the recording.\n\n{e}': '記録を開始できませんでした。\n\n{e}',
    'Could not write the guide.\n\n{e}': 'ガイドを書き込めませんでした。\n\n{e}',
    'Create the file `{file}` with this content:': 'ファイル `{file}` を次の内容で作成します。',
    'Delete the file `{file}`.': 'ファイル `{file}` を削除します。',
    'Folder': 'フォルダ',
    'Folder for the guide': 'ガイドの保存先フォルダ',
    'Folder:': 'フォルダ:',
    'Generate Guide': 'ガイドを生成',
    'Generate Guide…': 'ガイドを生成…',
    'Review Steps': 'ステップを見直す',
    'Review Steps…': 'ステップを見直す…',
    'Tidy the recorded steps before writing the guide. The recording itself is not changed: Reset All Edits always brings it back as recorded.': 'ガイドを書く前に、記録したステップを整えます。記録そのものは変更されません。「すべての編集をリセット」でいつでも記録したとおりに戻せます。',
    'Preview as:': 'プレビュー:',
    'Hide': '隠す',
    'Show': '表示する',
    'Leave this step out of the guide, or put it back': 'このステップをガイドから外す、または戻す',
    'Merge with Next Edit': '次の編集とまとめる',
    "Show this edit and the next edit of the same file as one change, from the first one's before to the second one's after. Edits that undo each other leave the guide.": 'この編集と同じファイルの次の編集を、最初の編集前から 2 つ目の編集後までの 1 つの変更として示します。互いに打ち消し合う編集はガイドから外れます。',
    'Split': '分割',
    'Undo the merge: show each edit as recorded': 'まとめを解除し、各編集を記録したとおりに示します',
    'Add Note After…': '後ろにメモを追加…',
    'Remove Note': 'メモを削除',
    'Remove a note added here with Add Note After. A recorded note cannot be removed: Hide leaves it out of the guide.': 'ここで Add Note After により追加したメモを取り除きます。記録中に書いたメモは削除できません。Hide でガイドから外せます。',
    'Your own heading for this step; empty keeps the usual one': 'このステップ独自の見出し。空欄なら通常の見出しのままです',
    'A paragraph of yours, shown after the step': 'ステップの後に表示する、あなたの説明文',
    'Note:': 'メモ:',
    'Leave out the screenshots': 'スクリーンショットを外す',
    'Heading:': '見出し:',
    'Comment:': 'コメント:',
    'Reset All Edits': 'すべての編集をリセット',
    'Hidden: {heading}': '非表示: {heading}',
    'No change left: {heading}': '変更なし: {heading}',
    'Not in this guide: {heading}': 'このガイドには含まれない: {heading}',
    '{heading} (+{k} merged)': '{heading}（+{k} 件をまとめた）',
    'Hidden: this step is left out of the guide.': '非表示: このステップはガイドから外れています。',
    'The merged edits undo each other, so the guide leaves them out.': 'まとめた編集が互いに打ち消し合うため、ガイドには含めません。',
    'The plain OpenFOAM guide leaves this FoDE operation out: it changed no file.': 'この FoDE の操作はファイルを変更しなかったため、OpenFOAM のみのガイドには含めません。',
    'Throw away every edit and show the steps as recorded?': 'すべての編集を捨て、記録したとおりのステップに戻しますか?',
    'Could not save the edits.\n\n{e}': '編集を保存できませんでした。\n\n{e}',
    'Save': '保存',
    'Saved.': '保存しました。',
    'Save the changes made in this window?': 'このウィンドウで行った変更を保存しますか?',
    'Keep the edits for Generate Guide…; this window stays open': '編集を「ガイドを生成…」のために保存します。このウィンドウは開いたままです',
    'Save, then write the guide; this window stays open': '保存してからガイドを書きます。このウィンドウは開いたままです',
    'Take back the last change (Ctrl+Z)': '直前の変更を取り消します (Ctrl+Z)',
    'Make again the change Undo took back (Ctrl+Shift+Z)': '取り消した変更をやり直します (Ctrl+Shift+Z)',
    'Lesson steps saved; Generate Guide… uses them.': 'レッスンのステップを保存しました。「ガイドを生成…」はこれを使います。',
    'Guide: {case}': 'ガイド: {case}',
    'In the guide:': 'ガイド内の表記:',
    'In this guide, `${variable}` stands for the folder that holds your cases. Replace it with the folder you use, or define it in your shell with `export {variable}=<your folder>`.': 'このガイドでは、`${variable}` はケースを置くフォルダを表します。お使いのフォルダに読み替えるか、シェルで `export {variable}=<お使いのフォルダ>` と定義してください。',
    'It did not run to the end.': '最後まで実行されませんでした。',
    'It finished without errors.': 'エラーなく終了しました。',
    'It stopped with an error.': 'エラーで停止しました。',
    'It was still running when the lesson was recorded.': 'レッスンの記録時点では実行中でした。',
    'Lesson Recording': 'レッスン記録',
    'Lesson Recording: {e}': 'レッスン記録: {e}',
    'Lesson recording started.': 'レッスンの記録を開始しました。',
    'Lesson recording stopped.': 'レッスンの記録を停止しました。',
    'Note for the guide:': 'ガイドに入れるメモ:',
    'Note recorded.': 'メモを記録しました。',
    'Open `{file}` and make the following change.': '`{file}` を開き、次の変更を行います。',
    'Recording a lesson. Click to add a note or stop the recording.': 'レッスンを記録中です。クリックしてメモの追加や記録の停止ができます。',
    'Remove `{key}` (it was `{old}`).': '`{key}` を削除します（元の値は `{old}`）。',
    'Remove the entry `{key}`:': 'エントリ `{key}` を削除します。',
    'Run this command in the case folder:': 'ケースのフォルダで次のコマンドを実行します。',
    'Run this command in the case folder; the output is saved in `{log}`:': 'ケースのフォルダで次のコマンドを実行します。出力は `{log}` に保存されます。',
    'Select Changed Entry for Screenshots': 'スクリーンショットで変更したエントリを選択',
    'Start Lesson Recording': 'レッスン記録の開始',
    'Start Over': '最初からやり直す',
    'Start…': '開始…',
    'Step {n}: 3-D view': 'ステップ {n}: 3D ビュー',
    'Step {n}: Edit {file}': 'ステップ {n}: {file} を編集',
    'Step {n}: Note': 'ステップ {n}: メモ',
    'Step {n}: {title}': 'ステップ {n}: {title}',
    'Step {n}: Run {command}': 'ステップ {n}: {command} を実行',
    'Step {n}: tree view': 'ステップ {n}: ツリービュー',
    '{guide}: steps {steps} have screenshots taken while your real folder path was in the step text; the picture may show it. Write it anyway?': '{guide}: ステップ {steps} のスクリーンショットは、実際のフォルダのパスがステップの文中にある状態で撮影されています。画像にパスが写っている可能性があります。それでも書き込みますか？',
    'The changes to `{file}` are shown as a diff:': '`{file}` の変更を差分で示します。',
    'Written:\n{paths}': '書き込みました:\n{paths}',
    "{n} picture(s) could not be read from the recording and were left out.": (
        "記録から {n} 枚の画像を読み込めなかったため、手順書から外しました。"
    ),
    'Both': '両方',
    '{lo} to {hi}': '{lo} ～ {hi}',
    'from {lo}': '{lo} 以上',
    'up to {hi}': '{hi} 以下',
    '{axis} range {span}': '{axis} 軸の範囲 {span}',
    '"{option}" ticked': '「{option}」にチェック',
    'the X column on the vertical axis, the plotted column on the horizontal one': 'X の列を縦軸に、プロットする列を横軸に',
    'no grid': 'グリッドなし',
    'no legend': '凡例なし',
    'The result was not recorded.': '結果は記録されていません。',
    'The variable name must start with a letter or _ and use only letters, digits and _.': '変数名は英字か _ で始め、英字・数字・_ だけを使ってください。',
    'This case already has a lesson recording. Continue it, or start over? Starting over deletes the recorded steps and pictures (the .fode-lesson folder).': 'このケースにはすでにレッスンの記録があります。続けますか、それとも最初からやり直しますか？ やり直すと、記録したステップと画像（.fode-lesson フォルダ）が削除されます。',
    'This case has no lesson recording.': 'このケースにはレッスンの記録がありません。',
    'This command created or changed: {files}.': 'このコマンドで作成または変更されたファイル: {files}。',
    'Variable name:': '変数名:',
    'Your folder names never appear in the guide: the folder below is written as the variable instead, so students can use their own.': 'あなたのフォルダ名はガイドに現れません。下のフォルダは変数として書かれるので、受講者は自分のフォルダに読み替えられます。',
    'recording': '記録中',
    '{folder} already holds {name}. Replace it (and its images)?': '{folder} にはすでに {name} があります。置き換えますか（画像も含む）？',
    '● REC': '● REC',

    # ── Lesson Recording: FoDE operations, guide styles ──────────────────────
    "Step {n}: {kind}": "ステップ {n}: {kind}",
    "Plot these data; the result should look like this:": "次のデータをプロットします。結果は次のようになります。",
    "The plot is made from these data:": "プロットは次のデータから作ります。",
    "The geometry looks like this:": "形状は次のように見えます。",
    "Step {n}: picture": "ステップ {n}: 画像",
    "This saved the file `{name}`.": "ファイル `{name}` を保存しました。",
    "This changed: {files}.": "変更されたファイル: {files}。",
    "Data set": "データセット",
    "Column": "列",
    "X": "X",
    "Time": "時刻",
    "title \"{title}\"": "タイトル「{title}」",
    "image size {w} × {h} in": "画像サイズ {w} × {h} インチ",
    "Plot settings: {settings}.": "プロット設定: {settings}。",
    "Choose {menu} (or type the command below in the terminal, in the case folder):": "{menu} を選びます（またはケースのフォルダで、ターミナルに次のコマンドを入力します）。",
    "Step {n}: Add the function object {name}": "ステップ {n}: 関数オブジェクト {name} を追加",
    "Step {n}: Save an image of the 3-D view": "ステップ {n}: 3D ビューの画像を保存",
    "Step {n}: Create the Allrun scripts": "ステップ {n}: Allrun スクリプトを作成",
    "Step {n}: Stop the background run": "ステップ {n}: バックグラウンド実行を停止",
    "Step {n}: Change files": "ステップ {n}: ファイルを変更",
    "Set:": "設定:",
    "Once the run has stopped, FoDE puts the original `stopAt` back in `system/controlDict`.": "実行が止まると、FoDE は `system/controlDict` の `stopAt` を元の値に戻します。",
    "FoDE operation: {kind}.": "FoDE の操作: {kind}。",
    "Change the files {names}.": "ファイル {names} を変更します。",
    "Step {n}: Picture of the geometry": "ステップ {n}: 形状の画像",
    "Step {n}: Create Allrun": "ステップ {n}: Allrun を作成",
    "Step {n}: Stop the running solver": "ステップ {n}: 実行中のソルバーを停止",
    "Step {n}: plot": "ステップ {n}: プロット",
    "{axis} axis \"{label}\" (logarithmic)": "{axis} 軸「{label}」（対数）",
    "Step {n}: Post-process ({what})": "ステップ {n}: 後処理（{what}）",
    "Step {n}: Restore 0/ from 0.orig": "ステップ {n}: 0.orig から 0/ を復元",
    "Step {n}: Clean the case (Allclean)": "ステップ {n}: ケースをクリーン（Allclean）",
    "Step {n}: Clean the case": "ステップ {n}: ケースをクリーン",
    "Step {n}: Run Allrun": "ステップ {n}: Allrun を実行",
    "Choose {menu} (or type the command below in the terminal, in the case folder); the output is saved in `{log}`:": "{menu} を選びます（またはケースのフォルダで、ターミナルに次のコマンドを入力します）。出力は `{log}` に保存されます。",
    "Step {n}: Put stopAt back": "ステップ {n}: stopAt を元に戻す",
    "Choose {menu}, select the template `{template}` and name it `{name}`.": "{menu} を選び、テンプレート `{template}` を選んで、名前を `{name}` にします。",
    "Choose {menu}, tick the columns below, then click {button}.": "{menu} を選び、下の列にチェックを入れてから {button} をクリックします。",
    "Click {button} in the 3-D view.": "3D ビューの {button} をクリックします。",
    "Choose {menu} and write {scripts}.": "{menu} を選び、{scripts} を書き出します。",
    "Choose {menu}. FoDE sets `stopAt writeNow` in `system/controlDict`, so the solver writes the current time and stops.": "{menu} を選びます。FoDE が `system/controlDict` に `stopAt writeNow` を設定するので、ソルバーは現在の時刻を書き出して停止します。",
    "Create the file {names} from the file list's right-click menu.": "ファイルリストの右クリックメニューからファイル {names} を作成します。",
    "Back up a file: FoDE writes the copy {names}.": "ファイルをバックアップします。FoDE がコピー {names} を書き込みます。",
    "Delete {names}: right-click it in the file list and choose {label}.": "{names} を削除します。ファイルリストで右クリックし、{label} を選びます。",
    "Duplicate a file as {names}: right-click it in the file list and choose {label}.": "ファイルを {names} として複製します。ファイルリストで右クリックし、{label} を選びます。",
    "Copy a file into the case as {names}: in the file list, choose {label}.": "ファイルを {names} としてケースにコピーします。ファイルリストで {label} を選びます。",
    "Duplicate the directory as {names} from the file list's right-click menu.": "ファイルリストの右クリックメニューからディレクトリを {names} として複製します。",
    "Delete the directory {names} from the file list's right-click menu.": "ファイルリストの右クリックメニューからディレクトリ {names} を削除します。",
    "Delete the backup files {names} with {menu}.": "{menu} でバックアップファイル {names} を削除します。",
    "Step {n}: Restore stopAt": "ステップ {n}: stopAt を復元",
    "Step {n}: Create {file}": "ステップ {n}: {file} を作成",
    "Step {n}: Delete {file}": "ステップ {n}: {file} を削除",
    "Step {n}: Back up a file": "ステップ {n}: ファイルをバックアップ",
    "Step {n}: Copy {file}": "ステップ {n}: {file} をコピー",
    "Step {n}: Copy {file} into the case": "ステップ {n}: {file} をケースにコピー",
    "Step {n}: Copy a directory": "ステップ {n}: ディレクトリをコピー",
    "Step {n}: Delete a directory": "ステップ {n}: ディレクトリを削除",
    "Step {n}: Delete backup files": "ステップ {n}: バックアップファイルを削除",
    "{axis} axis \"{label}\"": "{axis} 軸「{label}」",
    "all functions": "すべての関数",
    "Step {n}: Plot the results": "ステップ {n}: 結果をプロット",
    "Step {n}: Export the plot script": "ステップ {n}: プロットのスクリプトを書き出す",
    "Step {n}: Export the plotted data": "ステップ {n}: プロットしたデータを書き出す",
    "Step {n}: Save a plot animation": "ステップ {n}: プロットのアニメーションを保存",
    "Entry": "エントリ",
    "Click Add. FoDE writes `system/{name}` and adds `#includeFunc {name}` to `system/controlDict`.": "「追加」をクリックします。FoDE が `system/{name}` を書き込み、`system/controlDict` に `#includeFunc {name}` を追加します。",
    "Overlays shown: {names}.": "表示中のオーバーレイ: {names}。",
    "Step {n}: Result plot": "ステップ {n}: 結果のプロット",
    "Step {n}: Plot script": "ステップ {n}: プロットのスクリプト",
    "Step {n}: Plotted data": "ステップ {n}: プロットしたデータ",
    "Step {n}: Plot animation": "ステップ {n}: プロットのアニメーション",
    "{axis} axis logarithmic": "{axis} 軸は対数",
    "Which kind of guide? The FoDE guide names FoDE's menus and dialog choices; the plain OpenFOAM guide shows only the file changes and the commands, for a student who does not use FoDE.": "どちらのガイドにしますか？ FoDE 向けのガイドは FoDE のメニューとダイアログの選択を示します。素の OpenFOAM 向けのガイドはファイルの変更とコマンドだけを示し、FoDE を使わない受講者向けです。",
    "FoDE guide (menus and dialogs)": "FoDE 向けガイド（メニューとダイアログ）",
    "Plain OpenFOAM guide (files and commands)": "素の OpenFOAM 向けガイド（ファイルとコマンド）",
    # ── Lesson Recording: leaving a case, note pictures, viewed steps ─────────
    '3-D view': '3D ビュー',
    'A summary of it:': 'その要約:',
    'Check the case for these problems:': 'ケースについて、次の問題がないか確認します。',
    'Choose {menu} and open `{log}`.': '{menu} を選び、`{log}` を開きます。',
    'Choose {menu}, copy `{src}` as `{dst}`, and open the copy.': '{menu} を選び、`{src}` を `{dst}` としてコピーし、コピーを開きます。',
    'Choose {menu}, save the case as `{dst}`, and open the new case.': '{menu} を選び、ケースを `{dst}` として保存し、新しいケースを開きます。',
    'Choose {menu}.': '{menu} を選びます。',
    'Continue recording in {target}': '{target} で記録を続ける',
    'Copy the case folder and work in the copy:': 'ケースのフォルダをコピーし、コピーで作業します。',
    'FoDE showed: {kind}.': 'FoDE の表示: {kind}。',
    'Go to the case folder:': 'ケースのフォルダに移動します。',
    'It lists:': '次の項目が一覧されます。',
    'It points out what went wrong:': '問題点が示されます。',
    'It should report:': '次のように報告されるはずです。',
    'Its lesson recording (being recorded now) goes to the trash too.': 'このケースのレッスン記録（現在記録中）も一緒にゴミ箱に入ります。',
    'Look at the end of `{log}`.': '`{log}` の末尾を見ます。',
    'No problems found.': '問題は見つかりません。',
    'Not checked:': '確認していない項目:',
    'Open the case `{dst}` ({menu}).': 'ケース `{dst}` を開きます（{menu}）。',
    'Picture:': '画像:',
    'Rename or move the case folder `{src}` to `{to_dir}`, and open it again.': 'ケースのフォルダ `{src}` を `{to_dir}` に名前変更または移動し、もう一度開きます。',
    'Rename or move the case folder:': 'ケースのフォルダを名前変更または移動します。',
    'Step {n}: Check the case': 'ステップ {n}: ケースを確認',
    'Step {n}: Check the case for problems': 'ステップ {n}: ケースの問題を確認',
    'Step {n}: Copy the case as {to}': 'ステップ {n}: ケースを {to} としてコピー',
    'Step {n}: Duplicate the case as {to}': 'ステップ {n}: ケースを {to} として複製',
    'Step {n}: Go to the case {to}': 'ステップ {n}: ケース {to} に移動',
    'Step {n}: Look at the log summary': 'ステップ {n}: ログの要約を見る',
    'Step {n}: Look at the log {log}': 'ステップ {n}: ログ {log} を見る',
    'Step {n}: Open the case {to}': 'ステップ {n}: ケース {to} を開く',
    'Step {n}: Rename the case folder to {to}': 'ステップ {n}: ケースのフォルダを {to} に名前変更',
    'Step {n}: Save the case as {to}': 'ステップ {n}: ケースを {to} として保存',
    'Stop recording': '記録を停止',
    'The case passes the usual checks.': 'ケースは通常のチェックに合格します。',
    'The following steps are done in `{to}`.': '以降のステップは `{to}` で行います。',
    'The lesson recording is running in {case}. Continue it in {target}? The steps recorded so far move with it, and the guide will say that you went on in the other case.': 'レッスンの記録は {case} で実行中です。{target} で続けますか？ ここまでに記録したステップも一緒に移り、ガイドには別のケースで作業を続けたことが書かれます。',
    'The lesson recording was stopped. Case > Lesson Recording > Start… on the same case offers to continue it.': 'レッスンの記録を停止しました。同じケースで Case > Lesson Recording > Start… を選ぶと、続きから記録できます。',
    'The recording could not follow you into {target}, so it was stopped. It stays in the previous case.\n\n{e}': '記録を {target} に移せなかったため、停止しました。記録は元のケースに残っています。\n\n{e}',
    'The summary reads:': '要約は次のとおりです。',
    '… (shortened: the rest is not shown)': '…（省略：残りは表示していません）',
    # ── related cases (services/case_group.py) ──
    "Cases that belong with this one: one takes in another's mesh (mergeMeshes), or one script runs them all. Click to switch.": "このケースと組になっているケースです。一方がもう一方のメッシュを取り込む (mergeMeshes) か、ひとつのスクリプトがまとめて実行します。クリックで切り替えます。",
    "⇄ Related Cases ({count})": "⇄ 関連ケース ({count})",
    "{name}  ({role})": "{name}  ({role})",
    "Related cases (this case: {role})": "関連ケース（このケース: {role}）",
    "⇄ {name}  ({role})": "⇄ {name}  ({role})",
    "main case": "メインケース",
    "Open This Case": "このケースを開く",
    "Open the case this step belongs to. Its steps can be run, and its logs opened, from its own Allrun Steps.": "このステップが属するケースを開きます。そのケースのステップの実行とログの表示は、そのケース自身の Allrun Steps から行えます。",
    "All cases ({script} of the folder)": "全ケース（フォルダの {script}）",
    "{folder}/{script}, {count} cases": "{folder}/{script}、{count} ケース",
    "{solver} needs an oversetInterpolation dictionary in fvSchemes (its method entry chooses how the meshes exchange values); without it the solver stops as it starts.": "{solver} には fvSchemes の oversetInterpolation 辞書が必要です（その method でメッシュ間の値の受け渡し方を選びます）。ないと、ソルバーは起動時に停止します。",
    "There is no zoneID field, and {solver} reads one to tell the meshes apart: 0 for the background, 1 and up for each overset mesh. Add 0/zoneID and set it with setFields.": "zoneID の場がありません。{solver} はこれを読んでメッシュを区別します（背景が 0、重合メッシュが 1 以上）。0/zoneID を追加し、setFields で値を設定してください。",
    "mergeMeshes takes in the case '{case}', and there is no such folder where this line looks for it. A case copied without the case it merges is the usual reason.": "mergeMeshes はケース '{case}' を取り込みますが、この行が探す場所にそのフォルダがありません。取り込む相手のケースを置いてきたままケースをコピーした、というのがよくある原因です。",
    "The mesh of '{case}' does not touch this case's mesh at all: their blockMeshDict boxes are apart. Overset meshes have to overlap. Check the coordinates and the scale entry of both.": "'{case}' のメッシュは、このケースのメッシュとまったく重なっていません。両者の blockMeshDict のボックスが離れています。重合格子は重なっている必要があります。両方の座標と scale を確認してください。",
    "The mesh of '{case}' is about {ratio} times the size of this case's and contains all of it. One of the two blockMeshDict files is probably in other units: check the scale entry of both.": "'{case}' のメッシュは、このケースのメッシュの約 {ratio} 倍の大きさで、全体を含んでいます。2 つの blockMeshDict のどちらかの単位が違う可能性があります。両方の scale を確認してください。",
    "cases": "ケース",
    "Show related cases' block meshes": "関連ケースのブロックメッシュを表示",
    "Show the block meshes of the cases that belong with this one --\nan overset main case and its mesh cases -- as outlines, with the\nfaces of their overset patches filled. Drawn from each case's own\nblockMeshDict as written: before topoSet, subsetMesh or\nsnappyHexMesh, and without mesh motion.": "このケースと組になっているケース（重合格子のメインケースと\nメッシュ用ケース）のブロックメッシュを輪郭で表示し、overset\nパッチの面を塗ります。各ケースの blockMeshDict に書かれたとおり\nに描きます。topoSet・subsetMesh・snappyHexMesh の前の形で、\nメッシュの移動は反映しません。",
    "mesh donor": "メッシュ提供ケース",
    "related case": "関連ケース",
    "Duplicate Case Group…": "ケースグループを複製…",
    "Duplicate Case Group": "ケースグループを複製",
    "'{name}' belongs to a group of cases that work together:": "'{name}' は、組になって動くケースグループの一部です:",
    "Duplicate the Whole Group": "グループ全体を複製",
    "This Case Only": "このケースのみ",
    "The cases name each other by relative paths in their scripts. A copy of one case alone no longer finds the others.": "これらのケースは、スクリプト内の相対パスで互いを参照しています。ひとつだけを複製すると、ほかのケースを見つけられなくなります。",
    "Failed to duplicate the case group:\n{e}": "ケースグループの複製に失敗しました:\n{e}",
    "{count} cases duplicated to:\n{dest}\n\nOpen the copy of '{name}' now?": "{count} 個のケースを複製しました:\n{dest}\n\n'{name}' のコピーを今すぐ開きますか？",
    'the top level of the file': 'ファイルの最上位',
    'the {name} dictionary': '{name} 辞書',
    '{release} has no extrude model called {model}: the same model is called {instead} there. Change extrudeModel to {instead}.': '{release} には {model} という押し出しモデルはありません。同じモデルがそこでは {instead} という名前です。extrudeModel を {instead} に変えてください。',
    '{release} has no extrude model called {model}, so extrudeMesh will stop as it starts. Its models are: {models}.': '{release} には {model} という押し出しモデルがないため、extrudeMesh は起動直後に停止します。使えるモデル: {models}',
    "extrudeModel is written as a dictionary (type {model}), the layout of OpenFOAM-13 and later, but {release} reads it as a word, so extrudeMesh will stop as it starts. Write extrudeModel {model}; and put the model's settings in a {coeffs} dictionary.": 'extrudeModel が辞書（type {model}）として書かれています。これは OpenFOAM-13 以降の書き方で、{release} は単語として読むため、extrudeMesh は起動直後に停止します。extrudeModel {model}; と書き、モデルの設定は {coeffs} 辞書に入れてください。',
    "{release}'s {model} model reads the axis point as axisPt. This file calls it point, OpenCFD's name, which {release} does not read. Rename point to axisPt.": '{release} の {model} モデルは軸上の点を axisPt として読みます。このファイルでは OpenCFD 版の名前 point になっており、{release} はこれを読みません。point を axisPt に改名してください。',
    'The {model} model needs {key}, and the file does not have it, so extrudeMesh will stop asking for it. {release} reads it from {place}.': '{model} モデルには {key} が必要ですが、ファイルにないため、extrudeMesh はそれを求めて停止します。{release} は {place} からこれを読みます。',
    "{release} reads the {model} model's {key} from {place}, but this file has it in {found}, where it is not read, so extrudeMesh will stop asking for it. Move it to {place}.": '{release} は {model} モデルの {key} を {place} から読みますが、このファイルでは読まれない {found} にあるため、extrudeMesh はそれを求めて停止します。{place} に移してください。',
    "{release} reads the {model} model's settings from a {want} dictionary, and this file has them in {have} — another release's name for it — so extrudeMesh will stop asking for them. Rename {have} to {want}.": '{release} は {model} モデルの設定を {want} 辞書から読みますが、このファイルでは別のリリースでの名前 {have} に書かれているため、extrudeMesh はそれを求めて停止します。{have} を {want} に改名してください。',
    '(model settings could not be read)': '（モデルの設定を読み取れません）',
    '(source mesh or surface not found)': '（元のメッシュまたは表面が見つかりません）',
    '(source meshed by snappyHexMesh: not drawn)': '（元メッシュは snappyHexMesh で作られるため描画しません）',
    '(source patch not in blockMeshDict)': '（元のパッチが blockMeshDict にありません）',
    '(the mesh is moved before extrudeMesh: not drawn)': '（extrudeMesh の前にメッシュが移動されるため描画しません）',
    '(this model is not drawn)': '（このモデルは描画しません）',
    'Show extrudeMesh previews': 'extrudeMesh のプレビューを表示',
    'Show what extrudeMeshDict will build: the source patch swept the\nway the model moves it, with the axis and arc of a wedge or sector\nand the direction of a linear extrusion. The source patch is read\nfrom the blockMeshDict of this case or of the case sourceCase names,\nas written: curved edges are drawn straight.': 'extrudeMeshDict が作るものを表示します。元のパッチをモデルどおりに\n押し出した形に、wedge・sector の軸と円弧、直線押し出しの方向を\n添えます。元のパッチは、このケースまたは sourceCase が指すケースの\nblockMeshDict から、書かれたとおりに読みます（曲線エッジは直線で\n描きます）。',
    'extrude': 'extrude',
    'extrudeMesh colour': 'extrudeMesh の色',
    'swept outline, source faces filled': '押し出し形状の輪郭（元の面は塗りつぶし）',
    '(this OpenFOAM does not read it as written: see Tools > Check Case)': '（この OpenFOAM は書かれたとおりには読みません。Tools > Check Case を参照）',
    "Foundation {version} and later read this file only when "
    "constant/{new} is missing: a legacy fallback that still works.":
        "Foundation {version} 以降は constant/{new} がないときだけこのファイルを読みます。今も動く旧来のフォールバックです。",
    "Foundation {version} renamed this file {new}, but still reads it "
    "when {new} is missing: a legacy fallback that still works. "
    "OpenCFD reads only this name.":
        "Foundation {version} はこのファイルの名前を {new} に変えましたが、{new} がないときは今もこれを読みます。今も動く旧来のフォールバックです。OpenCFD はこの名前しか読みません。",
}
