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

## MCU のビルドとモック

AVR-GCC 14.2.0、avr-libc 2.2.1、binutils-avr 2.43.50.20250108 を使用しました。Python 3.12 環境の依存は pymcuprog 3.19.4.61、pyserial 3.5、intelhex 2.3.0 です。

```sh
cp -R Power/firmware "$work/fw"
(cd "$work/fw" && sh build.sh && sha256sum power.hex && python3 test_flash.py)
```

ATtiny402 用 970 バイト、HEX の SHA-256 は原本と同じ `b2a08e5ba4b8be599ddf6592fe11547e61b5ce445f8ff9a361b21c8de0d64170` です。模擬ポート選別、署名不一致、消去・書き込み・照合の呼出し順、検証失敗など9件が成功しました。テスト中の書き込み表示はモックです。MCU の動作、実際の消去・書き込み、Windows 接続、Pi 連携は試していません。
