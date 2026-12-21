# 廉価版の検査専用 SD イメージ ｜ EXPERIMENTAL

**PC 内のファイルまでで止めます。カードに書かないでください。** [初心者ガイド](../README.md)の模擬撮影の後、開発者が TF 用の部品を照合するための追加作業です。起動や撮影ができる完成 OS としては使えません。SDK・IQ・生成物は非公開の作業フォルダーに置き、再配布しません。

## 1　準備

Ubuntu 24.04 x86_64 で [SDK の取得と ARM 試験](../SDK.md) を済ませ、同じ端末の lite ディレクトリで実行します。専用のクリーンな SDK コピーを使います。パスに空白を含めず、十分な空き容量（目安 25 GiB 以上）を確保します。初回は依存ソースのダウンロードが必要です。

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

一般ユーザーで実行します。出力先は毎回新しい build/sd-… です。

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
- ext4 はマウントせず e2fsck と debugfs で検査します。userdata は 256 MiB、photos は空。rootfs は 32 MiB で init、litecam、ローダー、libc、libjpeg、MIS5001 の IQ の6ファイルに限定し、ELF の依存先も照合します。アカウント、シェル、鍵、SSH・DHCP・配信サービスは収録しません。実機のポート検査は未実施です。
- [模擬試験](smoke.sh)は像から展開した ARM アプリとライブラリを QEMU ユーザーモードで使い、PC の一時フォルダーで JPEG 保存、別プロセスでの書き出し、全バイト一致、再復号と寸法を検査します。カーネルや PID 1 は実行しません。
- [最小 init](init.c) は PID 1 の場合だけ /proc と /userdata のマウントを試みます。[保存先検査](../mount.c)に失敗すると blocked を報告します。成功時も撮影、ネットワーク、OFF 出力、自動停止は開始しません。実機の ISP・自動露出処理、写真領域の権限設計、読み取り専用の非特権 SSH サービスは未統合です。

## 3　今回の記録

SDK 全体を取得し、ホストと Ubuntu 24.04 コンテナに工程を分けて実行しました。統合スクリプトの単一環境での一括実行は未確認です。上流由来の多数のパッケージを含む構成は 300 秒で host-gettext-gnu のビルド中に打ち切りました。検査用には ARM と外部ツールチェーン設定を引き継いだ最小構成でビルドを完了し、必要なランタイムだけを選んで梱包しました。

検査用ファイルは 336,592,896 バイト、今回の SHA256 は `e00ae5246f0186e0e54ce9ebda60e649ddd05366d37fbbe2fd925acb1fa4a59f`。時刻や UUID により再生成時は変わります。展開検査と ARM 模擬試験に合格し、別途、試験コピーの boot 先頭を1バイト変更すると検査で拒否されました。実機の検証条件と発注保留は[初心者ガイド](../README.md)に従います。
