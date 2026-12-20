# KidsCamera を PC で試す

Raspberry Pi Zero 2 W と標準画角の Camera Module 3（IMX708）で、写真を JPEG に保存するカメラの試作です。

**まずはステップ 1〜3 で、PC に 8 色の写真を 1 枚作りましょう。** カメラも SD カードも不要です。ステップ 4 からは、同じ PC で Raspberry Pi 用の OS とアプリをまとめたファイルを作ります。

> **experimental（試験版）**　実機での起動・撮影・電源断は未検証です。このガイドのゴールは PC 上でのファイル検査です。基板・筐体の組み立て、配線、機器への書き込みは改良版の確認後に案内します。

## ホスト試験

Ubuntu で cmake、g++、libturbojpeg0-dev、python3-pil を用意します。ホスト版はカラーバー専用です。

### 1. 作業用の PC を準備する

64 ビットの Ubuntu 24.04（x86_64）、インターネット接続、ソフトをインストールする権限を用意します。端末を開き、以下のコマンドを上から順に実行してください。エラーが出たら、その段階で止めて末尾の「困ったとき」を確認します。

```sh
sudo apt-get update
sudo apt-get install -y git file build-essential cmake libturbojpeg0-dev python3 python3-pil
```

初めての方はホームフォルダーにソースを取得します。すでに取得済みなら、そのフォルダーに移動してください。Buildroot を使うので、作業場所のパスには空白を入れないでください。

```sh
cd ~
git clone https://github.com/akrym1582/simple-camera.git
cd simple-camera
ls app/CMakeLists.txt external/configs/kidscam_defconfig
```

**確認**　2 つのファイル名が表示されれば準備完了です。以降はこのフォルダーで作業します。`sudo` はパッケージのインストール時だけに使います。

### 2. PC 用のアプリを作ってテストする

ここでの「ホスト」は作業中の PC です。CMake がビルドの準備をし、コンパイラーが C++ のソースから実行ファイルを作ります。出力先は `build/` です。

```sh
cmake -S app -B build -DPython3_EXECUTABLE=/usr/bin/python3
cmake --build build
ctest --test-dir build --output-on-failure
```

**確認**　最後に `100% tests passed` と表示され、次の試験が通ることを確認します。

| 試験 | 確認すること |
|---|---|
| `round_trip` | JPEG を開き直したときの寸法と色、書き込み失敗時の後片付け、既存ファイルの保護 |
| `settle` | ピントや明るさ、色が安定したと判断するタイミング |
| `shutter` | 模擬ボタンの接点の揺れや長押し、処理中の連打で撮影が重複しないこと |

### 3. 最初の JPEG を作る

PC 版はカメラの代わりにカラーバーを生成します。実行するたびに新しいフォルダーを作るので、同じ手順で何度でも試せます。

```sh
sample_dir=$(mktemp -d build/sample-XXXXXX) &&
build/kidscam "$sample_dir/bars.jpg" &&
file "$sample_dir/bars.jpg"
```

**確認**　端末に `JPEG 4608x2592 bytes=` とファイルの大きさが表示されます。ファイルマネージャーで `build/` 内の新しい `sample-…` フォルダーを開き、`bars.jpg` を表示します。左端が黒、右端が白で、縦に 8 本の色帯が並んでいれば成功です。PC で試すだけならここまでです。

## 4. Raspberry Pi 用のビルドを準備する（任意）

Buildroot は、Linux とアプリ、必要なライブラリをまとめて作るツールです。PC で別の CPU（ここでは ARM の AArch64）用にプログラムを作ることをクロスビルドと呼びます。初回はダウンロードとコンパイルに時間がかかり、完成ファイルよりも大きな作業領域が必要です。`df -h .` で空き容量を確認しましょう。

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

**確認**　`out/images/sdcard.img` ができ、検査の出力に `OK: experimental AArch64 kidscam` と `OK: MBR` が含まれます。検査はイメージ内のアプリ、カメラの調整データ、起動ファイル、領域の構成を読み取ります。マウントは不要です。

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

## 実機での合格条件

以下は将来の評価項目です。現在の試験版は UART の root ログインにパスワードがなく、Wi-Fi と Bluetooth は無効で SSH は含みません。起動時の確認項目は `KIDSCAM_BOOT_OK`、写真領域の読み書き、再起動後のファイル保持です。`KIDSCAM_MOUNT_ERROR` は領域の準備に失敗したことを示します。自動フォーマットはありません。

### 撮影処理の仕様と未検証項目

ここからは改良版の確認後に使う評価メモです。AF は自動でピントを合わせる機能、IPA はカメラの画像処理を調整するモジュールです。

640×360 を要求して連続取得後、4608×2592 に再設定します。各段階で連続 AF が合焦し、露光時間×アナログゲインと赤・青ゲインが最初の値から ±5% 内に 4 フレーム続いた時点の stable_ms を記録します。各段階で 15 秒を上限に待ちます。既存名には保存できません。同じディレクトリの一時ファイルに書き、close 成功後にハードリンクで名前を付けます。ext4 等のハードリンク対応が必要です。書込みエラー時には一時ファイルを削除します。電源断や強制終了時の復旧と永続化は未対応です。

約 20 cm と遠景を交互に各 5 枚、毎回別名で撮ります。失敗時は標準エラーと dmesg を保存し、IPA と調整データの欠落、CSI 接続、ドライバー、AF の状態を確認します。正常停止後、Linux PC で写真領域を開き、10 枚の寸法、ピント、色、向きと暗所での挙動を確認してください。
