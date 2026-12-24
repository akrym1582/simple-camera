# KidsCamera

## 主候補　Rev.SOC5.17（試作・発注保留）

**[部品と薄型ケースの組立ガイド](hardware/soc517/README.md)** ｜ [Mini A の Linux と模擬撮影](soc513/README.md)

単3形 NiMH 3本、Mini A、SC3336 B、2インチ液晶。M516 基板を維持して本体を38 mmに薄型化しました。実カード書込み・通電・USB 直結・子どもの使用は保留です。

![SOC5.17 前面と背面、旧版との厚さ比較](hardware/soc517/SOC517_Exterior.png)

## 旧版　Rev.SOC5.16（試作・発注保留）

**[部品選び・組立・配線と検査](hardware/soc516/README.md) ｜ [Linux・模擬撮影・5.16 用開発像](soc513/README.md)**

Mini A ＋ SC3336 B、2インチ液晶、単3形 NiMH 3本。幅127.8 mm の小型案です。図の**右側**が今回の設計です。PC 直結、通電、SD 書込み、子どもの使用は保留です。

![左は比較用の2本案、右が主候補の3本案](hardware/soc516/fig/SOC516_Comparison.png)

## 旧版　Rev.SOC5.13（設計記録・発注保留）

**[初めに読む　部品・組立・配線図](hardware/soc513/README.md) ｜ [Mini A 用 Linux と撮影ソフト](soc513/README.md) ｜ [シャッターと液晶の模擬試験](soc513/BENCH.md)**

Luckfox Pico Mini A ＋ SC3336 B、2インチ液晶、単3形ニッケル水素電池3本。実機未検証です。USB を PC に挿すと給電が切り替わり、書込中の写真を失う可能性があります。**PC 直結、通電、実カード書込、子どもの使用は保留**です。

![SOC5.13 外観と操作部](hardware/soc513/fig/view-1.png)

## 別案・旧版の入口

以下の Pi 用手順・SD 像や以前の Pico Pro 用設計は Mini A に流用できません。[構成比較の独立した検討資料](https://github.com/akrym1582/simple-camera/pull/19) も参照できます。

## 高画質版

Raspberry Pi Zero 2 W ＋ Camera Module 3（標準画角・IMX708）

[PC で模擬撮影と JPEG 保存を試す](#kidscamera-を-pc-で試す) ｜ [P2.6 基板・Rev M ケースの発注前確認](hardware/p26/README.md)

## 廉価版

Luckfox Pico Pro（LAN 端子付き）＋ MIS5001 A

[P3.2A2 基板・L3 A3 ケースの初心者向け注文・組立ガイド](hardware/lite/l3-a3-p32a2/README.md) ｜ [PC で設計データを検査する](hardware/lite/l3-a3-p32a2/VERIFY.md)

---

## KidsCamera を PC で試す

ここからは**高画質版専用**の手順です。廉価版には Raspberry Pi 用の SD イメージを使えません。

**まずはステップ 1〜3 で、PC に 8 色の写真を 1 枚作りましょう。** カメラも SD カードも不要です。ステップ 4 からは、同じ PC で Raspberry Pi 用の OS とアプリをまとめたファイルを作ります。

> **experimental（試験版）**　実機での起動・撮影・電源断は未検証です。このガイドのゴールは PC 上でのファイル検査です。[Rev M ケースと P2.6 基板](hardware/p26/) はどちらも**発注保留**です。組み立て、配線、実機への接続・書き込み・通電は行いません。

## 1. 作業用の PC を準備する

64 ビットの Ubuntu 24.04（x86_64）、インターネット接続、ソフトをインストールする権限を用意します。端末を開き、以下のコマンドを上から順に実行してください。エラーが出たら、その段階で止めて末尾の「困ったとき」を確認します。

```sh
sudo apt-get update
sudo apt-get install -y ca-certificates git file build-essential cmake libturbojpeg0-dev python3 python3-pil
```

初めての方はホームフォルダーにソースを取得します。すでに取得済みなら、そのフォルダーに移動してください。後で Buildroot を使うためパスに空白を含めず、写真の識別情報を保存できる Linux のファイルシステム（例として ext4）を使います。

```sh
cd ~
git clone https://github.com/akrym1582/simple-camera.git
cd simple-camera
ls app/CMakeLists.txt external/configs/kidscam_defconfig
```

**確認**　2 つのファイル名が表示されれば準備完了です。以降はこのフォルダーで作業します。`sudo` はパッケージのインストール時だけに使います。

## 2. PC 用のアプリを作ってテストする

ここでの「ホスト」は作業中の PC です。CMake がビルドの準備をし、コンパイラーが C++ のソースから実行ファイルを作ります。出力先は `build/` です。

```sh
cmake -S app -B build -DPython3_EXECUTABLE=/usr/bin/python3
cmake --build build
ctest --test-dir build --output-on-failure
```

**確認**　最後に `100% tests passed` と表示され、次の 6 件が通ることを確認します。保存試験は 100 枚の JPEG を作って読み直すため、ほかの試験より時間がかかります。

| 試験 | 確認すること |
|---|---|
| `round_trip` | JPEG を開き直したときの寸法と色、書き込み失敗時の後片付け、既存ファイルの保護 |
| `storage` | 100 枚の再読込、採番、同名競合、容量不足や中断、確定後の同期失敗 |
| `settle` | ピントや明るさ、色が安定したと判断するタイミング |
| `shutter` | 模擬ボタンの接点の揺れや長押し、処理中の連打で撮影が重複しないこと |
| `controls` | 仮想時計で待機・復帰、保存中の終了、電池低下時の警告と撮影制限 |
| `timing` | 人工ログから計算した中央値・95 パーセンタイル・失敗率 |

PC の電源を切ったり、実際の無線や GPIO を操作したりする試験はありません。[ボタンと省電力の動き](#ボタンと省電力制御のホスト試験) と [模擬電源監視・人工ログの集計](docs/power-timing.md) は後から個別に試せます。

## 3. 最初の JPEG を作る

PC 版はカメラの代わりにカラーバーを生成します。実行するたびに新しいフォルダーを作るので、同じ手順で何度でも試せます。

```sh
sample_dir=$(mktemp -d build/sample-XXXXXX) &&
build/kidscam "$sample_dir/bars.jpg" &&
file "$sample_dir/bars.jpg"
```

**確認**　最初の行に保存先、寸法、バイト数が表示されます。実行例は `"build/sample-L5cSb6/bars.jpg" JPEG 4608x2592 bytes=193567` です。フォルダー名やバイト数は環境や実行ごとに異なる場合があります。ファイルマネージャーで `build/` 内の新しい `sample-…` フォルダーを開き、`bars.jpg` を表示します。左から黒、青、緑、シアン（水色）、赤、マゼンタ（赤紫）、黄、白の順で、縦に 8 本の色帯が並んでいれば成功です。JPEG だけを試す方はここで終了です。保存に失敗したら、先に [終了コード](#写真の保存と失敗の見分け方) を確認してください。

## 4. Raspberry Pi 用のビルドを準備する（任意）

Buildroot は、Linux とアプリ、必要なライブラリをまとめて作るツールです。PC で別の CPU（ここでは ARM の AArch64）用にプログラムを作ることをクロスビルドと呼びます。ステップ 4 と 5 はセットで任意です。初回はダウンロードとコンパイルに時間がかかり、完成ファイルよりも大きな作業領域が必要です。`df -h .` で空き容量を確認しましょう。

```sh
sudo apt-get install -y bc bison cpio flex libssl-dev rsync unzip wget xz-utils mtools e2fsprogs
git submodule update --init --recursive
git submodule status
```

**確認**　`third_party/buildroot` に固定版 2026.02.3（コミット先頭 `679b9ead`）が入ります。カメラ固有の設定は [external/](external/) にあります。

初回は `out/` がない状態で次を実行します。既存のビルドを残して最初からやり直す場合は、別の空の作業場所にソースを取得してください。

```sh
make -C third_party/buildroot O="$PWD/out" BR2_EXTERNAL="$PWD/external" kidscam_defconfig
grep -E '^(BR2_aarch64|BR2_PACKAGE_KIDSCAM)=' out/.config
```

**確認**　`BR2_aarch64=y` と `BR2_PACKAGE_KIDSCAM=y` の 2 行が表示されます。

## 5. 試験用 SD イメージを作って検査する

```sh
make -C out
sha256sum out/images/sdcard.img
LC_ALL=C python3 tools/check-image.py out/images/sdcard.img
```

**確認**　`out/images/sdcard.img` ができ、検査の出力に `OK: experimental AArch64 kidscam` と `OK: MBR` が含まれます。検査はイメージ内のアプリ、カメラの調整データ、起動領域の製品マーカー `KIDSCAM.VER`、各領域の構成を確認します。マウントは不要です。**ここで完了です。SD カードへの書き込みは行いません。**

| 領域 | 容量 | 役割 |
|---|---:|---|
| p1 | 64 MiB | 起動ファイル（FAT） |
| p2 | 192 MiB | 読み取り専用の OS（ext4）。一時データはメモリ上の `/run` と `/tmp` に置く |
| p3 | 1024 MiB | 写真用の `/photos`（ext4、固定サイズ） |

先頭の 1 MiB を含めて合計 1281 MiB です。写真に使える容量は管理領域の分だけ小さくなります。

### 別の PC にコピーする場合（任意）

次の処理は初回の圧縮用です。元のイメージも残します。すでに圧縮ファイルがある場合は、新旧のファイルを混ぜないようにしてください。

```sh
(
  cd out/images &&
  xz -T2 -k sdcard.img &&
  xz -t sdcard.img.xz &&
  sha256sum sdcard.img sdcard.img.xz > SHA256SUMS &&
  sha256sum -c SHA256SUMS
)
```

両方が `OK` なら、`sdcard.img.xz` と同じビルドの `SHA256SUMS` を自分の Windows PC にコピーできます。コピー先で PowerShell を開き、次の結果と `sdcard.img.xz` の行の値が大文字・小文字を除いて一致することを確認します。

```powershell
Get-FileHash .\sdcard.img.xz -Algorithm SHA256
Get-Content .\SHA256SUMS
```

[GitHub Actions](.github/workflows/image.yml) は検査記録、ハッシュ、パッケージと Git の版情報だけを 7 日間保存します。別のビルドとはハッシュが異なる場合があります。イメージの配布条件は未確認です。再配布前に `make -C out legal-info` の結果と、ファームウェアやツールチェーンを含む各ライセンス、ソース提供義務の確認が必要です。

カーネルの固定コミットは `packages.json` の `linux.downloads` にあります。Zero 2 W 用の `raspberrypizero2w_64_defconfig` から Bootlin glibc、bcm2711 カーネル設定と `broadcom/bcm2710-rpi-zero-2-w` を継承しています。クロックは変更していません。

## 困ったとき

| 症状 | 最初に確認すること |
|---|---|
| `app` が見つからない | `pwd` と `ls` でステップ 1 の作業場所にいるか確認します。 |
| `TURBOJPEG` や `PIL` が見つからない | ステップ 1 のパッケージとステップ 2 の Python の指定を確認します。 |
| `File exists` と表示される | 既存の写真を保護するため、同名保存を拒否します。ステップ 3 を最初の行から再実行します。 |
| Buildroot が途中で止まる | 空き容量と通信状態、最初に出たエラーを確認します。ダウンロードの中断なら接続を戻して `make -C out` を再実行します。 |

## ソースを読む順番

1. [main.cpp](app/main.cpp) で画像の取得、JPEG 圧縮、保存の順を追います。
2. [camera.hpp](app/camera.hpp) が共通の窓口です。[PC 版](app/bars.cpp) と [実機版](app/device.cpp) で画像の入手方法が変わります。[安定判定](app/settle.hpp) は実機から得たピント・露出・色の情報を使います。
3. [シャッター入力](app/input/shutter.hpp) と [撮影状態](app/core/capture.hpp) は [模擬試験](app/tests/shutter.cpp) で確認できます。物理ボタンと単発撮影コマンドの接続は未実装です。

## 次に読む資料

- [廉価版 L3 A3・P3.2A2 の注文・組立ガイド](hardware/lite/l3-a3-p32a2/) は LAN 端子付き Luckfox Pico Pro 用です。短絡保護などの確認が残り、発注保留です。
- [PC での個体設定と QR の作成・復旧](docs/pc-setup.md) は別の作業です。ステップ 5 の汎用イメージの検査に個体設定は不要です。鍵、QR、バックアップ、設定済みイメージは非公開で保管し、Git やログに残さないでください。このイメージでは本体への設定取込みや無線サービスは動きません。
- [Rev M と P2.6 の発注前確認](hardware/p26/) で基板単体とケースの保留事項を確認できます。電池接点と給電条件は未確認です。**GPIO 5 V と Pi USB の同時給電は禁止です。**

### 旧版の資料

[Rev E の組立図・STEP・印刷用 STL・検査手順](hardware/revE/README.md) を参照してください。液晶を使わず、本体を貫通するファインダーで構図を決める試作です。電源基板と単3形電池ホルダーの形状は仮です。

## 写真の保存と失敗の見分け方

[保存処理](app/storage/photo.cpp) は既存の写真を上書きしません。ステップ 3 ではファイル名を指定しています。自動採番を試す場合は次の 2 行を実行します。保存先は Linux の拡張属性と上書き禁止の名前変更に対応した場所（例として ext4）が必要です。

```sh
photo_dir=$(mktemp -d build/photos-XXXXXX) &&
build/kidscam --auto "$photo_dir"
```

新しいフォルダーには `IMG_00000001.jpg` ができます。2 行目だけを再実行すると、既存の最大番号の次が使われます。カメラの日時には依存しません。

JPEG と 128 ビットのランダムな写真 ID（拡張属性）を同じディレクトリの一時ファイルに書き込み、ファイルの同期（fsync）と close が成功してから、`renameat2(RENAME_NOREPLACE)` で上書きせず名前を一度に確定します。最後に親ディレクトリを同期します。終了コードは `build/kidscam` の直後に `echo $?` で確認します。ステップ 3 の成功後は最後の `file` の終了コードになる点に注意してください。

| 終了コード | 状態と対応 |
|---|---|
| 0 | 両方の同期が成功しました。 |
| 1 | 新しい写真の確定前に失敗しました。原因を確認してください。既存ファイルは上書きしません。 |
| 2 | 引数が不正です。 |
| 3 | ファイル名は確定しましたが、親ディレクトリの同期に失敗しました。永続性は不明です。自動再試行せず、表示されたパスとログを確認してください。 |

## ボタンと省電力制御のホスト試験

`ctest --test-dir build -R '^controls$' --output-on-failure` で仮想時計と模擬入出力を使います。[制御ライブラリ](app/core/controls.hpp) は ARM 向けにもコンパイルします。撮影 CLI と実機のイベントループはまだ接続していません。GPIO 操作、無線起動、アンマウント、OS 停止、電源遮断は実行しません。

- 起動時に押されている電源ボタンは一度離してから有効になります。入力にはチャタリング除去済みの電源状態を渡します。2 秒以上の長押しで終了を要求します。
- 無操作 30 秒でセンサー停止を要求します。待機中の最初のシャッターには撮影 ID を 1 件発行し、復帰完了後に同じ ID で撮影を要求します。無線の準備完了は撮影の条件に含みません。閲覧操作は無操作時間だけをリセットし、定期照会は操作として数えません。
- 緑の点灯は準備完了、緑の間欠 1 回は待機、2 回は復帰中です。青 2 回は転送中、橙の点灯は保存中です。赤の点滅回数は 1 が合焦警告、2 がカメラ異常、3 が保存失敗、4 が確定後の同期失敗、5 が終了処理の失敗です。保存成功音はファイルと親ディレクトリの同期成功時だけ要求します。
- 無操作 180 秒または長押しで新規受付を止め、進行中の撮影・保存を待ちます。転送の完了を待つ猶予は暫定 5 秒です。超過時は中止完了を待ちます。続いて AP 停止、写真領域の同期、アンマウントの成功を順番に確認してから終了要求を記録します。停止済みの AP は停止成功として扱う想定です。

電池の閾値は未校正です。模擬入力での赤の点滅回数 6〜8 と低電圧時の転送中止は [電源監視の試験](docs/power-timing.md) にまとめています。

## 実験者向けの補足

実機での起動・撮影・電源断は未試験です。撮影時は、ピント合わせ（AF）が 3 秒で安定しなくても、露出と色が安定した新しい画像なら警告付きで続行します。各段階で 15 秒以内に映像が安定しなければ失敗します。保存成功だけではピントの確認はできません。

試験版は UART の root ログインにパスワードがありません。従来の単体評価用のカード準備、起動確認、UART 撮影、保存・中断時の詳しい仕様は [実験者向けの記録](docs/experiments.md) に分けています。
