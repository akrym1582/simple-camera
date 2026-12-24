# 廉価版の検査専用 SD イメージ ｜ EXPERIMENTAL

**PC 内のファイルまでで止めます。カードに書かないでください。** [初心者ガイド](../README.md)の模擬撮影の後、開発者が TF 用の部品を照合するための追加作業です。起動や撮影ができる完成 OS としては使えません。SDK・IQ・生成物は非公開の作業フォルダーに置き、再配布しません。

## 1　準備

Ubuntu 24.04 x86_64 で [初心者ガイド](../README.md) の取得手順から新しい作業フォルダーを用意します。[SDK の取得と ARM 試験](../SDK.md) は固定版を git checkout したところで止めて構いません。以降は同じ端末の lite ディレクトリで実行します。専用のクリーンな SDK コピーを使います。パスに空白を含めず、十分な空き容量（目安 25 GiB 以上）を確保します。初回は依存ソースのダウンロードが必要です。既存の完全版 SDK を使う場合は SDK にその絶対パスを設定し、下の sparse-checkout disable は省略します。

```sh
sudo apt-get install -y bc flex bison libssl-dev libncurses-dev libelf-dev rsync cpio unzip wget \
  python3-pyelftools python3-setuptools git file gawk gcc-multilib e2fsprogs dosfstools \
  device-tree-compiler u-boot-tools fakeroot libgnutls28-dev swig lz4 xz-utils zstd libfdt-dev \
  libpython3-dev make cmake pkg-config libgmp-dev libmpc-dev libmpfr-dev bzip2 xxd kmod \
  gettext patch build-essential ca-certificates python-is-python3 qemu-user python3-pil
git -C "${SDK:?}" sparse-checkout disable
git -C "$SDK" rev-parse HEAD
```

表示が `824b817f889c2cbff1d48fcdb18ab494a68f69d1` なら次へ。違う場合は SDK 取得から見直します。

## 2　組み立てと検査

一般ユーザーで実行します。新しい作業フォルダーでは build/ がまだ存在しないことを確認してください。出力先は毎回新しい build/sd-… です。

```sh
bash image/build.sh
```

[統合処理](build.sh)は Pro/Max SD_CARD 用定義の区画とツールチェーンを使い、U-Boot、SPL、Linux、最小 Buildroot 2023.02.6 を作ります。rk-emmc.config は上流の SD 用定義が指定する U-Boot 断片です。SPI NAND 用イメージは作りません。[梱包](pack.sh)は SDK の lf_blkenvpackage を使います。書き込み先のデバイス指定はありません。

最後に FIT、ext4 の成功表示、SHA256 と `ARM mock/export OK (2592, 1944)` がそろうことを確認します。再検査にはログの Private build に表示された作業ディレクトリへ移動し、同じ SDK とツールを使います。自分で生成したファイルだけを対象にします。

```sh
export PATH="$SDK/tools/linux/toolchain/arm-rockchip830-linux-uclibcgnueabihf/bin:$PATH"
python3 inspect.py && bash smoke.sh
```

- [展開検査](inspect.py)は sd_update.img の env、idblock、uboot、boot、userdata、rootfs を既定の位置から読み、元の各ファイルと比較します。env の CRC、FIT 既定のカーネルと DTB のハッシュと内容、MIS5001 の組み込みシンボルを検査します。TF・Ethernet・センサー有効、DHT11 除外、PWM8 等無効を確認します。追加オーバーレイは梱包しません。ブートローダーの実機での適用結果は未確認です。
- ext4 はマウントせず e2fsck と debugfs で検査します。展開時の所有者復元を fakeroot で模擬するので、sudo は不要です。実機のアクセス権の試験は別途必要です。userdata は 256 MiB、photos は空。rootfs は 32 MiB で init、litecam、ローダー、libc、libjpeg、MIS5001 の IQ の6ファイルに限定し、ELF の依存先も照合します。アカウント、シェル、鍵、SSH・DHCP・配信サービスは収録しません。実機のポート検査は未実施です。
- [模擬試験](smoke.sh)は像から展開した ARM アプリとライブラリを QEMU ユーザーモードで使い、PC の一時フォルダーで JPEG 保存、別プロセスでの書き出し、全バイト一致、再復号と寸法を検査します。カーネルや PID 1 は実行しません。
- [最小 init](init.c) は PID 1 の場合だけ /proc と /userdata のマウントを試みます。[保存先検査](../mount.c)に失敗すると blocked を報告します。成功時も撮影、ネットワーク、OFF 出力、自動停止は開始しません。実機の ISP・自動露出処理、写真領域の権限設計、読み取り専用の非特権 SSH サービスは未統合です。

## 3　検査の範囲と停止条件

| 確認対象 | 実機作業へ進めない理由 |
|---|---|
| 画像 | ドライバーと IQ の収録だけでは ISP の動作を判定できません。実センサーの新規フレーム、露出と色の収束、保存 JPEG の寸法と向きが未確認です。 |
| 電源 | 警告の検出から保存・同期・アンマウントまでの最悪時間を、低電圧かつ実負荷での電源保持時間と比較できていません。OFF 出力と自動停止は無効のままです。 |
| 短絡 | 基板より手前で同じセルの両極が短絡すると基板ヒューズを迂回します。[接点側の保護案](../../hardware/lite/l3-a3-p32a2/study/README.md)も遮断を保証できません。実電池で短絡試験をしないでください。 |

単3形 NiMH 3本の構成を維持しています。PC の検査に合格しても、発注・実機への書き込み・通電・子どもの使用は保留です。

## 4　今回の記録

Ubuntu 24.04 x86_64 の一般ユーザーで、固定 SDK を読み取り専用で参照し、新規クローンの lite から `bash image/build.sh` を実行しました。Buildroot の BR2_DL_DIR には patchelf 0.13 のソースアーカイブを用意し、Buildroot が SHA256 を検証しました。前回のビルド出力は使っていません。

一括実行は約5分17秒で終了コード 0。FIT・両 ext4・依存関係の展開検査に合格し、QEMU で保存した JPEG と書き出したファイルが一致しました。再復号の結果は 2592 × 1944 です。一般ユーザーでの初回試験で出た所有者復元の警告は、fakeroot 適用後の新規ビルドで解消しました。

検査用ファイルは 336,592,896 バイト、今回の SHA256 は `7e355da369c1b9acd578095efbc6959aeffd8d72055df44e18b6a272a7753ca2`。時刻や UUID により再生成時は変わります。以前の工程別試験では、試験コピーの boot 先頭を1バイト変更すると検査で拒否されました。上流の多数のパッケージを含む構成は以前の試行で 300 秒で打ち切っており、今回の合格範囲は検査用の最小構成に限ります。
