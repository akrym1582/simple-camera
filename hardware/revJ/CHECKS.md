# Rev J / P2.5 の照合記録（EXPERIMENTAL）

[ガイドに戻る](README.md) · [レビュー用製造データ](Power/review/)

原本は KidsCamera_J_P25.zip（14,908,831 bytes、SHA-256 `d3832c41a390346df7793d4a7f77b793d15a135244544856180ddee3ed69a12d`）。KidsCamera_J_3D.zip の CAD・Print・Images は同名ファイルが全て一致。単体と同梱の Guide PDF はバイナリが異なり、抽出テキストは一致しました。個別 STEP は再生成可能です。原本 ZIP、重複する図・ガイド、注文手順、書き込み用 Windows ランチャー、生成済み HEX は収録していません。

原本には個別のライセンス表記を確認できませんでした。第三者のモデルや標準ライブラリ一式は同梱していません。基板内の標準フットプリントについては [KiCad ライブラリの利用条件と設計への組込み例外](https://www.kicad.org/libraries/license/) を参照してください。製造や第三者素材の再配布許諾をここで保証するものではありません。

以下は Linux でリポジトリ直下から開始します。接続機器は不要です。作業コピーは一時ディレクトリに作ります。Python の最適化を有効にすると原本の検査が省略されるため、無効にしてください。

```sh
cd hardware/revJ
work=$(mktemp -d)
unset PYTHONOPTIMIZE PREVIEW
```

## 基板

KiCad CLI 10.0.9 と同版の標準フットプリント、Python 3 を使用しました。

```sh
python3 Power/check.py
```

- ERC、DRC、未接続、回路図との不一致は各0件。プロジェクトの除外設定は維持しています。ERC は単発グローバルラベルなど4項目、DRC はコートヤード未定義など5項目が検査対象外です。
- 回路図の LCSC 番号・値・フットプリントと BOM、購入確認表を比較しました。20品種、表面60点。KiCad 配置再出力と CPL の部品番号、面、X、Y、回転角が全点一致しました。左下原点に合わせ Y に 30 mm を加算し、角度は360度周期で比較します。J5 全40ピン、電池、ボタン、書き込み、LED、ブザーなどのネットも検査します。
- KiCad 10.0.8 由来の Gerber 10点と PTH・NPTH 2点は再出力と一致しました。版・作成日時のヘッダーと改行形式を比較から除いています。検査対象は P2.5 の同梱物と再出力です。指定資料に旧版 BOM・CPL はなく、版間の差は未確認です。
- 実装業者のゼロ度方向、極性、部品在庫、製造可否は未照合です。特に L1 のフットプリント名は FXL0630、指定部品は MS0630-1R0M です。ランドと高さを現物仕様で確認するまで発注できません。

## ケース

Python 3.12.14、CadQuery 2.7.0、VTK 9.3.1 を使用しました。原本のスクリプトは自身と同じ場所に出力するため、別々のディレクトリで実行します。

```sh
mkdir "$work/original" "$work/regen"
cp CAD/KidsCamera_J.step CAD/validate.py Print/*.stl "$work/original/"
cp CAD/*.py "$work/regen/"
python3 "$work/original/validate.py"
python3 "$work/regen/camera.py"
python3 "$work/regen/validate.py"
diff -u "$work/original/checks.txt" "$work/regen/checks.txt"
for file in Print/*.stl; do cmp "$file" "$work/regen/${file##*/}" || exit 1; done
cat "$work/regen/checks.txt"
```

原本と再生成の検査記録が一致し、STL 7点もバイト一致しました。STEP 再読込で有効な20ソリッド、全190組の交差体積は各 0.001 mm³ 未満。STL の境界・非多様体エッジは各0本。設計視点から前後各1,881本の視線が通りました。印刷公差や実際の撮影範囲は対象外です。

## U4

ATtiny402-SSN の物理ピンを KiCad の回路図から出力したネットリスト、基板パッド、[power.c](Power/firmware/power.c) と照合しました。Power/check.py は全8本のネット名に加え、シンボルの端子名と電気的な種類も検査します。方向は U4 から見たものです。

|物理番号|端子|ネット|方向と役割|
|---|---|---|---|
|1|VDD|MCU|電源入力。U5 が選択した電源。ADC はこの電圧を基準にする|
|2|PA6|TX|出力。RUN とともに出力設定し、R12 と反転段 Q4 を経て J5 の10番へ監視値を送る|
|3|PA7|MON|アナログ入力。R5・R6 各 100 kΩ で MID を半分にし、AIN7 で読む|
|4|PA1|KEY|入力。J4 の押下を検知し、両エッジ割り込みでスリープから復帰する|
|5|PA2|SAFE|入力。Low では起動を許可せず、動作中なら保持ループを抜ける|
|6|PA0 / UPDI|UPDI|双方向。J3 の4番に直結、3番から R25 経由。C は汎用出力に割り当てていない|
|7|PA3|RUN|出力。起動条件が揃うと昇圧を要求し、停止時に Low に戻す|
|8|GND|GND|電源の帰路。シンボル上は受動端子|

電池運転時は MCU 電源を保護後の総電圧の近似値として扱います。電源経路の電圧降下や ADC の誤差は実測が必要です。J3 からの給電中にこの値を電池電圧とみなせません。

P2.5 の配布物に P2.0 表記のソースとそこから再現できる HEX が同梱されています。変更履歴や作者の説明がなく、旧版の流用かコメントの更新漏れかは不明です。端子の整合からはヒューズ設定、基準電圧の校正、保護動作、実際の停止時期を保証できません。

## MCU のビルドとモック

AVR-GCC 14.2.0、avr-libc 2.2.1、binutils-avr 2.43.50.20250108 を使用しました。Python 3.12 環境の依存は テスト用の intelhex 2.3.0 のみです。

```sh
cp -R Power/firmware "$work/fw"
(cd "$work/fw" && sh build.sh && avr-objcopy -O binary -j .text power.elf text.bin && sha256sum power.hex text.bin && python3 test_flash.py)
```

ATtiny402 用 970 バイト、HEX の SHA-256 は原本と同じ `b2a08e5ba4b8be599ddf6592fe11547e61b5ce445f8ff9a361b21c8de0d64170` です。コメント追加前後の ELF から抽出した .text もバイト単位で一致しました。SHA-256 は `de3576ea95c97844e24f0af892aa972550c7996a298a15d91ffb38063d0d6d8f` です。保護条件と閾値は変更していません。

公開版では実機用バックエンド、ポート列挙、消去・書き込みの呼び出しを削除しました。原本の処理順はテスト内の文字列でのみ模擬します。模擬ポート選別、HEX、処理順のモデル、依存先と関数呼び出しの検査、CLI 停止の計11件が成功しました。正しい HEX がある状態でも、通常実行と `--force COM2` 指定の両方で案内を出して終了コード1で停止します。実機や Windows での検証は行っていません。
