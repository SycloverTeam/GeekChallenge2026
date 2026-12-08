#include <stdio.h>

/* 魔改流密码（非标准），用于生成密文，与 chal.c 算法必须逐位一致 */
int main(void){
    unsigned char key[] = {0x13,0x37,0xde,0xad,0xbe,0xef,0xc0,0xde};
    char flag[] = "SYC{m0d1f13d_str34m_c1ph3r_n0t_st4nd4rd}";
    int flen = (int)(sizeof(flag) - 1);

    unsigned char S[256];
    int i;
    for (i = 0; i < 256; i++) S[i] = (unsigned char)i;

    /* 魔改 KSA: 初始 j=0x42, j 更新加常数 0x9e */
    int j = 0x42;
    for (i = 0; i < 256; i++){
        j = (j + S[i] + key[i & 7] + 0x9e) & 0xff;
        unsigned char t = S[i]; S[i] = S[j]; S[j] = t;
    }

    /* 魔改 PRGA: 初始 j=0x1d, j 更新加 i, 输出索引加 0x37, 先丢弃 8 字节 */
    int ii = 0, jj = 0x1d;
    int d;
    for (d = 0; d < 8; d++){
        ii = (ii + 1) & 0xff;
        jj = (jj + S[ii] + ii) & 0xff;
        unsigned char t = S[ii]; S[ii] = S[jj]; S[jj] = t;
    }
    unsigned char out[64];
    int n;
    for (n = 0; n < flen; n++){
        ii = (ii + 1) & 0xff;
        jj = (jj + S[ii] + ii) & 0xff;
        unsigned char t = S[ii]; S[ii] = S[jj]; S[jj] = t;
        unsigned char k = S[(S[ii] + S[jj] + 0x37) & 0xff];
        out[n] = (unsigned char)(flag[n] ^ k);
    }
    printf("flen=%d\n", flen);
    printf("{");
    for (n = 0; n < flen; n++) printf("0x%02x%s", out[n], (n == flen - 1) ? "" : ",");
    printf("};\n");
    return 0;
}
