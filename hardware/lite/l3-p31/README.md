# KidsCamera 廉価版 ｜ Rev L3 ケース・P3.1 基板

> 過去案です。現候補は [L3 A3・P3.2A2](../l3-a3-p32a2/) です。両版のデータは混用しないでください。

**EXPERIMENTAL・発注保留。電池室の幅が足りません。** LAN 端子付き Luckfox Pico Pro（ヘッダーなし）と MIS5001 A を想定した設計記録です。[高画質版](../../) とケース・基板・配線・ソフトを混用しないでください。ここでは PC でファイルを確認するところまで扱います。電池挿入、通電、書き込みは行いません。

## 1. ケースを開く

[組立 STEP](CAD/KidsCamera_L3_Keep.step) を mm 単位で開きます。突起とフードを除く外殻は 144 × 113 × 40 mm。Pico は背板側、LAN 端子を残す構成です。基板や電子部品の形状は空間確認用です。

| 部品 | 編集・照合用 | STL |
|---|---|---|
| 前ケース | [Front](CAD/Front.step) | [Front](CAD/Front.stl) |
| 電池室付き背板 | [Rear](CAD/Rear.step) | [Rear](CAD/Rear.stl) |
| 電池蓋 | [Door](CAD/Door.step) | [Door](CAD/Door.stl) |
| ボタンのランナー | [Runner](CAD/Runner.step) | [Runner](CAD/Runner.stl) |

[外形の生成元](CAD/design.py) と [基板包絡](CAD/PowerEnvelope.step) も収録しています。[穴径ゲージ](CAD/Gauge.stl) と [電池室の部分試験片](CAD/FitTest.stl) は本体4点に含めません。

### 指定ホルダーは現形状に収まりません

[メーカー図面 3111A-1099](https://akizukidenshi.com/goodsaffix/BH-311-1A.pdf) の BH-311-1A は幅 16.9 ± 0.5、長さ 57 ± 1、空の高さ 13.9 ± 0.5 mm です。電池装着時の高さは不明です。配布 STEP から測った内幅は 49.80 mm、中心ピッチは 16.45 mm です。

| 比較 | 1個の幅 mm | 3個分 mm | 内幅に対する不足 mm | 隣接包絡の重なり mm |
|---|---:|---:|---:|---:|
| 原本の簡略モデル | 15.70 | 47.10 | なし | なし |
| メーカー公称 | 16.90 | 50.70 | 0.90 | 0.45 |
| 幅上限 | 17.40 | 52.20 | 2.40 | 0.95 |

隙間と造形公差を加える前から不足します。原本の箱は 15.7 × 57.7 × 15.2 mm、配線逃げは +Y 側だけです。実部品の赤黒リードは反対端から出ます。両端の曲げと蓋の挟み込み、保持、隣接基板との距離を含む再設計が必要です。原形を保存しており、高画質版の補正形状は移植していません。

## 2. 基板と部品表を照合する

[KiCad プロジェクト](P31/KiCad/KidsCam.kicad_pro) から [回路図](P31/KiCad/KidsCam.kicad_sch) と [基板](P31/KiCad/KidsCam.kicad_pcb) を開きます。4層、65 × 45 mm、厚さ 1.6 mm。Pico の2列は裏面側、列間 17.78 mm、ピッチ 2.54 mm、板間 5 mm の想定です。[端子対応表](P31/Pins.csv) の J5 は P1→20、J7 は P40→21 です。実物のピン長や SD カードの抜き差し空間は未確認です。

[共通部品表](Common.csv) は2台分の購入単位です。[基板部品一覧](P31/Purchase_check.csv) と [案別の手実装部品](Manual.csv) も確認してください。各案の同じフォルダにある Gerber.zip、BOM.csv、CPL.csv の3点を一組として比較します。Quote フォルダには製造候補データだけを置いています。

| 案 | 上面の品種数 | 配置数／枚 | 共通作業に加えて手実装が必要な部品 |
|---|---:|---:|---|
| [E5](P31/Quote/E5/) | 18 | 56 | BZ1・F1・U4 |
| [E6](P31/Quote/E6/) | 19 | 57 | BZ1・F1 |
| [E8](P31/Quote/E8/) | 21 | 59 | なし |

案名の数字は原資料が想定した Extended 部品の数です。Pico、ヘッダー、電池線、スイッチは全案で別作業です。実装から外した部品は回路に必要です。**F1 の短絡は禁止です。** E5/E6 では対象部品の表面ペースト開口も除外しています。通常の KiCad 出力は E8 相当です。価格、部品区分、調達可否、工場プレビューの極性・回転・中心、製造審査は未確認です。

## 3. PC で原本と照合する

Linux でリポジトリ直下から実行します。依存パッケージの導入後はオフラインで検査できます。生成元を直接実行すると同名ファイルを上書きするため、一時フォルダで処理する以下の入口を使います。

```sh
cd hardware/lite/l3-p31
sha256sum -c SHA256SUMS
python3 check_variants.py
# KiCad 10 と同版の標準フットプリントライブラリが必要
python3 check_board.py
python3.12 -m venv /tmp/kc-l3-cad
/tmp/kc-l3-cad/bin/python -m pip install cadquery==2.7.0 cadquery-ocp==7.8.1.1.post1 vtk==9.3.1
/tmp/kc-l3-cad/bin/python check_case.py
# 任意。実写真を使わない PC 用評価
python3.12 -m venv /tmp/kc-l3-lens
/tmp/kc-l3-lens/bin/python -m pip install numpy==2.2.6 opencv-python-headless==4.12.0.88
/tmp/kc-l3-lens/bin/python -B research/test_lens.py
```

| 検査 | ローカル再検査の結果 |
|---|---|
| [ケース](check_case.py) | STL 6点のバイト列と STEP 6点のソリッド数・有効性・体積・表面積・重心・外接範囲を比較。簡略モデル18体153組の重複は各0.001 mm³未満。STL の開放辺・非多様体辺は0。前後各2,077本の視線と蓋29姿勢で干渉なし。末尾の BLOCKED は上記の実部品との不一致を示します。 |
| [基板](check_board.py) | KiCad 10.0.9 で ERC・DRC・未接続・回路図との差は各0件。原本の検査設定を使用。40端子の表とネット、E8 の21品種59配置の型番・座標・回転・面を確認。Gerber 10ファイルとドリル2ファイルは日時・生成ツール版等のヘッダーと改行を除いて再出力と一致。 |
| [案別照合](check_variants.py) | E8 から原本の variants.py で再生成。各案の BOM・CPL・表ペーストの参照番号が一致し、CSV 6点と ZIP 内全36ファイルが配布データと一致。案間の CAM 差は表ペーストのみ。 |
| [レンズ補正研究](research/) | 合成16視点の校正、64行単位と全画面の補正一致、異なる寸法の拒否を確認。実レンズ未校正。撮影アプリには未統合。 |

### 今後の撮影・取り出し試験（実機未実施）

廉価版には Rockchip RV1106 用の独立した32ビットビルドが必要です。既存の Raspberry Pi 用 SD イメージは使用できません。このフォルダには起動イメージや撮影サービスを収録していません。

Luckfox の固定版設定では [メイン動画](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/project/app/rkipc/rkipc/src/rv1106_ipc/rkipc-mis5001-500w.ini#L38-L41) は 2592 × 1944、[JPEG スナップショット](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/project/app/rkipc/rkipc/src/rv1106_ipc/rkipc-mis5001-500w.ini#L139-L143) の既定値は 1920 × 1080、バッファは 1 MiB（1,048,576 バイト）です。**5MP 静止画の保存は未確認です。**

1. 実機で保存した JPEG 原本を PC で最後まで復号し、2592 × 1944 で画像に欠けがないことを確認します。設定値だけで判定せず、細部の多い被写体でもバッファ不足や途中切れを確認します。
2. SD を抜かずに LAN などの有線経由で1枚を PC に取り出し、保存元と転送先の SHA256 と復号後の寸法が一致することを確認します。Pico 接合後の USB-C 接続は禁止です。

## 4. 保留条件

- **Pico 接合後は USB-C 給電・PC 接続禁止。** P40 は VBUS と同電位で、逆給電対策は未確認です。P3.1 の約4.96 V は設計値です。低電圧起動、突入、撮影・保存ピーク、電圧降下、閉蓋時の発熱、停止・同期は未試験です。
- 電池の中間タップ T1–T2 間には F1 で保護できない短絡経路があります。セル単位の保護、逆挿入、絶縁、引張保持、付属 UL1007 AWG26 線と接点の許容電流は未検証です。
- 実寸、FFC・LAN 周辺の干渉、ねじ・爪・電池の保持、落下、繰り返し開閉、撮影品質と補正、子どもが使用する際の安全性は未検証です。

## 出所と収録範囲

提供原本 KidsCamera_L3_P31.zip（3,784,860 bytes、SHA256 `c8db4d32692f62ebcec34bec31aa0fa08c1e906c90dcae6a700639946292d34b`）から設計を変更せず収録しました。原本の KiCad は 10.0.8 です。[KiCad ライブラリの利用条件](https://www.kicad.org/libraries/license/) を確認してください。原資料独自の再配布許諾範囲は未確認です。

- 共通・手実装表は価格、配送、書き込み案内を省いた抜粋です。見積、費用計算、原本の注文・配線手順、旧検査ログは掲載していません。
- MCU_reference は別機種向け参考コードと消去・書き込みツールを含むため一式除外しました。回路図・配置 PDF はスクリプトを含む重複出力のため除外し、KiCad 編集元を残しました。
- Software の評価コードとチャートは research に隔離しています。個人の写真やプロファイルを追加しないでください。
