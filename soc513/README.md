# Mini A の Linux と写真保存 ｜ SOC5.17・旧 SOC5.16・旧 SOC5.13 共通

[主候補 SOC5.17](../hardware/soc517/README.md) ｜ [共通基板 M516](../hardware/soc516/README.md) ｜ 旧 [組立と端子図](../hardware/soc513/README.md) ｜ [リポジトリの入口](../README.md)

**EXPERIMENTAL　実カードへの書き込み・通電は保留です。** PC で写真保存と画面を試し、Mini A 用 Linux を生成できます。[開発像の仕組みと停止条件](BENCH.md)を先に確認してください。bench は RAM で自己検査して監督入力を待つ版、inspection は待機専用です。この2種類は実端子を駆動しません。別の [PANEL-LAB の操作・既存写真・マウント](PANEL.md) は技術者の検証用です。全構成で電源保持と USB サービスは無効です。以下の PC 試験にカメラや SD カードは不要です。

## 1　PC に Linux 環境を準備する

Ubuntu 24.04 LTS の x86_64 PC を使います。Windows では管理者 PowerShell で `wsl --install -d Ubuntu-24.04`、再起動後に Ubuntu のユーザーを作成し、ホームディレクトリで作業します。WSL でのビルドは未検証です。Windows 側のマウント先や空白を含むパスを避けてください。Mini にデスクトップ版 Ubuntu を入れる必要はありません。

```sh
sudo apt-get update
sudo apt-get install -y git build-essential python3 python3-pil libjpeg-dev file
cd "$HOME"
git clone --depth 1 --single-branch --branch main https://github.com/akrym1582/simple-camera.git kids513
cd kids513/soc513
make test
```

上は **マージ後** の通常手順です。マージ前に [PR #22](https://github.com/akrym1582/simple-camera/pull/22) を確認する場合だけ clone 行の `--branch main` を `--branch soc517/compact` に替えます。既存フォルダーは上書きしません。形式・接続・模擬端子・保存領域の C 試験が成功し、撮影13件＋校正1件の OK が出ます。

## 2　PC だけで撮影から取り出しまで試す

次の操作は合成した赤・灰・青の画像と白い線を使います。新規フォルダーに保存し、未補正と補正例を比べます。

```sh
trial=$(mktemp -d)
mkdir "$trial/DCIM"
python3 -c 'from test import fixture; import sys; sys.stdout.buffer.write(fixture())' > "$trial/input.nv12"
build/camera fixture "$trial/DCIM" "$trial/input.nv12"
build/camera fixture "$trial/DCIM" "$trial/input.nv12" -0.10
build/camera export "$trial/DCIM" IMG00000002.JPG > "$trial/copy.jpg"
cmp "$trial/DCIM/IMG00000002.JPG" "$trial/copy.jpg"
file "$trial/copy.jpg"
echo "$trial"
```

IMG00000001.JPG と IMG00000002.JPG ができ、左側の線の位置が変わります。cmp が無出力で成功し、JPEG が **2304 × 1296** ならこの段階は完了です。例の −0.10 は模擬入力専用です。上の出力先は毎回新規にします。シェルの `>` は既存ファイルを切り詰めるため、既存写真を指定しないでください。

次は同じターミナルで [シャッター・画面・長押しを試す](BENCH.md) に進めます。

### 画質調整の仕組み

- [SC3336 B の公称解像度](https://wiki.luckfox.com/SC3336-3MP-Camera/) と固定 SDK の [センサードライバー](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/sysdrv/source/kernel/drivers/media/i2c/sc3336.c#L465) を照合。[実機アダプター](sensor.c)は ARM のみ。Rockchip AIQ でセンサー名を確認し normal/day、AE・AWB 自動を指定、連続4回の収束報告を待ちます。90フレーム以内に収束しなければ保存しません。メタデータとフレームの厳密な時間対応や暗所の挙動は未確認です。
- [Mini 用ボード定義](https://github.com/LuckfoxTECH/luckfox-pico/blob/824b817f889c2cbff1d48fcdb18ab494a68f69d1/project/cfg/BoardConfig_IPC/BoardConfig-SD_CARD-Buildroot-RV1103_Luckfox_Pico_Mini-IPC.mk)の sc3336_CMK-OT2119-PC1_30IRC-F16.json を収録。実レンズ・モジュールと IQ の適合や実際のロード成功は未確認。ISP の白色点に手動ゲインを重ねません。実機は AIQ と ISP の BT.601 フルレンジを照合します。模擬入力 fixture は限定レンジ、fixture-full はフルレンジです。詳細は [メディア経路と校正](BENCH.md) を参照してください。
- [保存処理](camera.c)は中心 (1151.5,647.5) からの座標差を、半対角で正規化した半径 r に対し (1+k r²)/(1+max(k,0)) 倍して入力を逆引きします。輝度は双線形補間、色差は最近傍。画角が変わります。未校正は k=0、範囲は ±0.20。これは計算範囲で、レンズ性能の保証値ではありません。
- 実測後の開発用に [fit.py](fit.py) を用意しました。歪みのない基準格子を同じ画角・姿勢に位置合わせし、理想 x,y と撮影 u,v をネイティブ画素の CSV 4列（ヘッダーなし）で与えます。`python3 fit.py points.csv` で中央と四隅を含む12点以上から係数を求め、残差 RMS が2画素超なら拒否します。別の格子で直線性・周辺解像・色ずれを再確認し、改善がない場合は使用しません。偏心や接線歪みはモデル外です。検証後は開発像の CALIBRATION_CSV から撮影処理に係数を渡せます。
- [PC 試験](test.py)は入力色と補正位置、復号寸法、切断相当のプロセス終了と再開、容量不足相当の失敗、同名・同期失敗・排他・パス逸脱を確認します。実センサーの AE/AWB や実カードの電源断試験は含みません。

### 保存・終了・転送

同じ DCIM の排他ロックを撮影と書き出しで共有し、同時要求を拒否します。一時名へ JPEG を出力し、ファイル同期→上書き禁止の確定→ディレクトリ同期の順です。再起動後の次回保存で専用の一時名だけを片付け、確定済み番号を避けます。0 が成功、1 は失敗、2 は入力不正、3 は確定済みで同期不明、4 は保存先またはロックを取得できない状態です。3 では再撮影前に原本を照合します。

export は確定名1枚、transfer は接続単位で排他する読み取り用のプロセス間処理で、USB サービスはありません。将来は起動時の USB_NDET を確認し、撮影と読取専用 MTP のどちらか一方に固定します。回復が必要な ext4 は安定した電源下で検査を終えるまで公開しません。OS と PC の両方に書き込み可能な SD を渡さず、USB マスストレージも起動しません。

## 3　Mini A 用の開発像を生成する

Linux PC の空き容量は25 GiB 以上を推奨します。ツールと SDK は信頼できる提供元の利用条件を読み、他の作業から分離した環境に置きます。初回はダウンロードが必要です。セクション1の soc513 ディレクトリで実行します。

```sh
sudo apt-get install -y bc flex bison libssl-dev libncurses-dev libelf-dev rsync cpio unzip wget \
  python3-pyelftools python3-setuptools gawk gcc-multilib e2fsprogs dosfstools device-tree-compiler \
  u-boot-tools fakeroot libgnutls28-dev swig lz4 xz-utils zstd libfdt-dev libpython3-dev cmake \
  pkg-config libgmp-dev libmpc-dev libmpfr-dev bzip2 xxd kmod gettext patch ca-certificates \
  python-is-python3 qemu-user
export SDK="$HOME/luckfox-sdk-soc513"
git init "$SDK"
git -C "$SDK" fetch --depth=1 https://github.com/LuckfoxTECH/luckfox-pico.git 824b817f889c2cbff1d48fcdb18ab494a68f69d1
git -C "$SDK" checkout --detach FETCH_HEAD
bash image/build.sh panel517
out=$(cat build/current)
(cd "$out" && sha256sum -c SHA256SUMS)
python3 image/check_media.py "$out"
```

主候補は `panel517` です。旧 SOC5.16 は `panel516` を選びます。旧 SOC5.13 の場合のみ `bench`（RAM）、`inspection`（待機）、`panel`（旧パネル）に替えます。専用パネル版は [別の検証手順](PANEL.md) を参照してください。SDK は新規ディレクトリを使います。既に同じ完全版を取得済みなら SDK の変数だけ設定し、git の3行を省略します。失敗時は古い出力を使わず、最初のエラーを解消してから再実行します。出力は build/sd-… ごとに独立です。

- [生成処理](image/build.sh) は固定 SDK の SD_CARD / RV1103 Mini、32ビット ARM hard-float、U-Boot、Linux、最小 Buildroot 2023.02.6 を使用。SDK の一部ファイル名は共通の rv1106 です。[選択する DTS](image/mini.dts) は rv1103g-luckfox-pico-mini。Pro 用、Pi 用、SPI NAND 用は使いません。
- [展開検査](image/audit.py) は区画6個のオフセットと格納内容、env CRC、FIT 既定のカーネル・DTB と SHA256、SC3336 内蔵、他センサー無効、SD、既定のピン参照、ARM の依存、IQ、空の DCIM を確認します。rootfs は読み取り専用指定の ext4 32 MiB、別の写真領域は ext4 256 MiB。原案の SquashFS・動的 UUID 照合は未統合です。ログイン、共通鍵、リモートシェルは入れません。
- 実機 RAM 64 MiB のうち CMA 設定24 MiB。NV12 1枚約4.27 MiB、ドライバー用最大3枚と退避1枚で約17.1 MiB相当、RGB作業行6,912バイト。ISP・AIQ・カーネル・JPEG 等が別に必要です。CMA と空きメモリーを二重計上せず実機100枚でピーク・連続確保・発熱を測定するまで成立未確認です。
- 成功時は `SOC517-MiniA-PANEL-LAB.img`、同名の `.img.xz`、`SHA256SUMS`、`manifest.txt` ができます。日時・UUID によりハッシュは毎回変わります。検査像には SDK 由来の IQ・ライブラリが含まれ、再配布条件を確認できていません。公開 CI にアップロードせず、利用者の手元で生成します。

### 5.17 の検査結果

[M516 と SOC5.17 の区別・ケース確認](../hardware/soc517/README.md) ｜ [撮影処理の測定](SPEED.md)

[SHA256](../hardware/soc517/evidence/SHA256SUMS) と [内容一覧](../hardware/soc517/evidence/manifest.txt)。Ubuntu 24.04 の空の出力先で固定 SDK と取得キャッシュを使い、49af0ea 相当の make arm、kernel.sh、finish.sh を工程別に実行しました。生像336,592,896バイト、xz 5,464,192バイト。展開ハッシュ、M516 と SOC517 の DTB 識別、CSI、IQ、ARM 依存と空の写真領域を確認。QEMU 11件成功、ホスト専用の障害注入2件は除外。実機起動は未確認です。

### 旧 5.16 の検査結果

[ハッシュ](../hardware/soc516/evidence/SHA256SUMS) と [内容一覧](../hardware/soc516/evidence/manifest.txt) を公開しています。生成物は SOC516-MiniA-PANEL-LAB.img.xz です。実カードには書きません。

### 旧 5.13 の検査結果

**開発像 BENCH-RAM**　[チェックサム](evidence/bench/SHA256SUMS) ｜ [内容一覧](evidence/bench/manifest.txt)。Ubuntu 24.04 の新規出力先でソース取得キャッシュを使い、7744954 の `bash image/build.sh bench` を通しで実行しました。生イメージ336,592,896バイト、xz圧縮後5,457,212バイト。展開後の SHA256 一致。選択 DTB と IQ は追加検査でも照合済みです。像から抽出した ARM32 アプリで QEMU ユーザーモード9件合格、障害注入2件はホスト限定。RAM 自己検査のアプリ経路を含みます。起動・PID 1・配線・実レンズ・USB は試験していません。

**旧検査像（f943b377 時点）**　Ubuntu 24.04 の新規出力先で固定 SDK と取得済みソースキャッシュを使って生成しました。[チェックサム](evidence/SHA256SUMS) と [内容一覧](evidence/manifest.txt) はこの1回分です。生イメージ336,592,896バイト、xz圧縮後5,453,520バイト。展開検査を再実行し、取り出した ARM32 プログラムを QEMU ユーザーモードで実行して入力拒否・色と幾何・書き出しの3件に合格しました。故障注入はホスト専用のため ARM では除外。別コピーの boot 先頭（オフセット819200）の1バイトを変更した試験では検査が boot の不一致で停止しました。OS の起動やセンサー動作は確認していません。

## 4　SD カードへの書き込み方（将来の実機審査後のみ）

**ここで停止してください。PANEL-LAB、BENCH-RAM、INSPECTION-ONLY はすべて書き込み対象外です。** 実機で起動・撮影・終了できる版の承認と、対応機種・版・SHA256 が明示された配布物がそろってから次の手順を使います。

1. 写真をバックアップし、他の外付けディスクを外します。PC のカードリーダーを使います。カメラの USB に接続しません。圧縮ファイルと展開後の img の両方を同じ版の信頼できるチェックサムと照合します。
2. **Windows** では PowerShell の `Get-FileHash -Algorithm SHA256 ファイル名` で照合し、7-Zip 等で xz を展開します。`Get-Disk` をカード挿入前後に実行し、増えたディスク番号、機種、容量を確認。**Linux** では `sha256sum ファイル名.img.xz` で照合し、`xz -dk ファイル名.img.xz` で展開後に `sha256sum ファイル名.img` も照合します。`lsblk -o NAME,SIZE,MODEL,TRAN,TYPE,MOUNTPOINTS` の前後差で選びます。システム用・識別不能・容量不足なら中止します。
3. 両 OS とも [Raspberry Pi Imager](https://www.raspberrypi.com/software/) のカスタムイメージ指定で承認済み Mini A 用 img を選びます。Pi OS や Pi 向け個人設定は選びません。書込先のカード全体が消えるため、型番・容量を再確認してから書き込みと検証の両方を完了し、安全に取り外します。OS が初期化を促してもキャンセルします。Imager と実カードの組合せは未試験です。

## 5　予定の操作と切り分け

右上は短押し撮影・長押しでセッション終了、背面左からモード、前、次。正常終了は受付停止→保存・同期→アンマウント→電源保持解除の順を検証します。**物理操作と LCD は PANEL-LAB の承認済み試験経路に限定し、実機では未検証です。USB 転送と電源遮断は動作しません。** 電池で撮影中に USB をつなぐとハード側が先に給電を切ります。単なる充電器でも VBUS を検出します。充電や無停止切替はできません。

| 現象 | 先に確認すること |
|---|---|
| ビルドが止まる | SDK の版、空白のないパス、容量、依存取得。sudo でビルドしない |
| JPEG がない | 空き容量・入力寸法・終了コード。実機では IQ、CSI 向き、ISP、色形式、AE/AWB 未収束も要確認 |
| カードを読めない | 自動フォーマットしない。安定環境で複製し検査。復旧前に原本へ書かない |
| USB に現れない | 現版では無効。PC で試さず、[電源と配線の審査](../hardware/soc516/README.md)へ戻る |
