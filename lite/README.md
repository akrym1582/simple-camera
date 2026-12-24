# KidsCamera 廉価版を作る前に ｜ L3 A3・P3.2A2

**試作検討中。発注、業者への送信・見積依頼、実機への書き込み、接続、通電、電池の挿入、充電、子どもの使用は保留です。** 現在はステップ 1〜3 を PC だけで試せます。実機用の完成イメージはありません。

対象は LAN 端子のある **Luckfox Pico Pro（RV1106G2、128 MB）＋ MIS5001 5MP Camera (A)**。液晶なし、単3形 NiMH 3本の設計です。[高画質版](../README.md) の Pi 用イメージや配線、旧 P3.1 の製造ファイルは使いません。

## 1　PC に試験環境を用意する

Ubuntu 24.04 の x86_64 PC とインターネット接続を用意します。カメラやカードは不要です。初めての方は端末で順に実行します。すでに取得済みの場合は、対象の版に lite/ があることを確認してください。

```sh
sudo apt-get update
sudo apt-get install -y git build-essential libjpeg-dev python3-pil python3-paramiko openssh-client file
```

**取得方法はどちらか一方**を選びます。マージ前の main には lite/ がないため、[PR #18](https://github.com/akrym1582/simple-camera/pull/18) を確認する方は次の手順です。以前の作業フォルダーには上書きしません。

```sh
git clone --depth 1 --single-branch --branch lite/capture-workflow https://github.com/akrym1582/simple-camera.git simple-camera-pr18
cd simple-camera-pr18/lite
```

**#18 が main にマージされた後**に通常版を試す場合はこちらです。

```sh
git clone --depth 1 https://github.com/akrym1582/simple-camera.git
cd simple-camera/lite
```

ここからは共通です。上の cd が失敗したら、版とフォルダー名を確認してから続けます。

```sh
make test
python3 test_transfer.py
```

最後にそれぞれ **8 tests / OK、6 tests / OK** と出れば成功です。Python の仮想環境でライブラリが見つからない場合は、仮想環境を抜けて Ubuntu の python3 を使います。転送試験は一時鍵と PC 内部の通信路だけで SSH の本人確認と原本の受信を試します。LAN ポートを開きません。

## 2　仮のシャッターで1枚保存して取り出す

同じ端末で、毎回新しい写真フォルダーを作ります。各行は時刻（ミリ秒）、シャッター押下、電源押下、低電圧警告の順です。1が有効です。

```sh
trial=$(mktemp -d)
mkdir "$trial/photos"
printf '0 0 0 0\n30 0 0 0\n50 1 0 0\n80 1 0 0\n100 0 0 1\n' | build/litecam mock "$trial/photos"
build/litecam export "$trial/photos" > "$trial/copy.jpg"
file "$trial/copy.jpg"
sha256sum "$trial/photos/00000001.jpg" "$trial/copy.jpg"
echo "$trial"
```

**成功の目印** は saved が1回、次に受付停止・同期・模擬終了要求、同じハッシュが2行です。表示されたフォルダーで copy.jpg を開き、2592 × 1944、左から黒・赤・緑・青・白を確認します。これは合成画像です。最後の export は転送元が出力する最新の1枚をローカルで確認する操作です。

- 失敗したら saved の有無を確認します。終了コード1は入力や保存などの失敗、2は引数の誤り。3は確定後の同期などが不明なため、再試行前に写真を確認します。ファイル名は時計に依存しません。
- Linux の専用ディレクトリで一時書き込み、ファイル同期、上書きしないハードリンク、仮名削除、親ディレクトリ同期の順に処理します。FAT は対象外です。中断した .pending- ファイルは原本に昇格せず、起動後の採番や取り出しから外します。自動削除もしません。
- [SDK と ARM 試験](SDK.md) は開発者向けの追加検査です。[検査専用の SD イメージ](image/README.md) は PC 上で中身を調べるためのものです。書き込みには使いません。模擬結果だけで実際の5MP撮影や電源停止は確認できません。

## 3　図面と1台分の部材を照合する

[注文・組立ガイド](../hardware/lite/l3-a3-p32a2/README.md) の第1〜2節と[再検査記録](../hardware/lite/l3-a3-p32a2/VERIFY.md)を読みます。次は購入リストの照合用です。

| 1台分の候補 | 数量・確認点 |
|---|---|
| [Pico Pro](https://www.luckfox.com/EN-Luckfox-Pico-Pro) と [MIS5001 A](https://www.luckfox.com/MIS5001-5MP-Camera-A) | ヘッダーなし各1。対応する2レーン CSI フレキ1本の端子面と長さは要確認 |
| P3.2A2 | 1枚。[工場の部品表](../hardware/lite/l3-a3-p32a2/Board/Quote/BOM.csv) の上面26品種106点。予備や最低発注枚数は含めない |
| ケース | FrontA2、RearA3、DoorA3、RunnerA3 各1。三連リングはランナーに含む。開口検討用 STEP は対象外 |
| 別工程の部品 | 2.54 mm ピッチ20ピンヘッダー2列、TVBP06-B043CU-B 2個、BH-311-1A 3個、M3×10 なべねじとナット各5、線材、絶縁・引張保護材。ヘッダー高さ・保護材・セル側保護は要再選定 |
| 記録と転送 | microSD（TF）1枚、PC 用リーダー、RJ45 ケーブル、隔離した有線 LAN と DHCP。SD 容量と耐久条件は未決定 |
| 電源 | 同一仕様の単3形 NiMH 3本を想定。本体充電なし。今は空の寸法治具だけを使う |

**ここで止まります。** [LAN 開口と電池側保護の検討](../hardware/lite/l3-a3-p32a2/study/README.md)で、元ケースの壁と仮プラグが重なり、追加ヒューズ案でも弱ったセルの短絡遮断を保証できないことが分かりました。接点保護と配線経路、固定リングの薄肉、電源保持と実装の審査が済むまで、元データも検討案も発注できません。

## 4　将来、設計審査後に大人が担当する工程

1. **試作の承認後**、[注文手順と受領検査](../hardware/lite/l3-a3-p32a2/README.md)の第3〜6節で承認済みの版だけを照合します。見積と注文の許可は別です。工場は SMD を担当し、ヘッダー接合、スイッチと電池線、絶縁、ケース組立は別工程です。
2. **無通電の仮合わせ**にはノギス、拡大鏡、ドライバー、絶縁ゲージ、静電気対策を用意します。基板・部材に力を加えず、蓋の開閉、接点、ねじ、FFC、SD、LAN の抜き差しを確認します。接合を担当する技術者には温調はんだごて、排煙、導通・絶縁検査の設備が必要です。
3. **OS の準備**は [SDK の手順](SDK.md)で TF 用構成を確認します。実機書き込みは別審査です。起動イメージの内容、個体ごとの鍵、ログイン制限、GPIO 所有、異常時の電源保持を確認できるまで実行しません。
4. **完成判定は実機待ち**です。露出と色が安定してからシャッターを1回押し、新しい JPEG が1枚だけ残ること。隔離 LAN からその原本を取得して PC で開き、2592 × 1944 と保存元との SHA256 一致を確認すること。正常終了後の再起動でも同じ写真が読めて、続く1枚で上書きされないこと。保存中の警告、低電圧、満杯、通信断、発熱、保持・落下も別途合格が必要です。
