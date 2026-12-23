// 検査用イメージでは GPIO・USB・カードのマウントを開始しない。
#include <unistd.h>
int main(void) {
    if (getpid()!=1) return 1;
    for (;;) pause();
}
