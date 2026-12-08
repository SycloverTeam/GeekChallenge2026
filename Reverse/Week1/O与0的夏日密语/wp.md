这一题看大部分选手都选择硬吃混淆，优化源码来写的，这里就不在说了。但是其实如果是人来做的话我认为还是选择合适的优化，先编译再反编译来做更快一点。

这题的混淆主要就是把**标识符混淆**，把**常量都变二进制**，把一些**运算变成简单等价**

这些在编译的时候基本都会被优化，实测下来开o1优化效果最好

````c
int __fastcall main(int argc, const char **argv, const char **envp)
{
  __int64 i; // rax
  char *v5; // rcx
  int v6; // edi
  int j; // edx
  char v8; // si
  char *v9; // rax
  __int64 k; // rax
  int v11; // edi
  int v12; // esi
  int v13; // ecx
  char *v14; // rdx
  char v15; // r8
  char *v16; // rax
  char *v17; // rdi
  char v18; // r8
  char *v19; // rdx
  char v20; // bl
  char *v21; // rax
  __int64 v22; // rax
  const char *v23; // rdi
  char v24[8]; // [rsp+0h] [rbp-1B8h] BYREF
  _BYTE v25[8]; // [rsp+8h] [rbp-1B0h]
  char s[64]; // [rsp+10h] [rbp-1A8h] BYREF
  _BYTE v27[40]; // [rsp+50h] [rbp-168h] BYREF
  char v28; // [rsp+78h] [rbp-140h] BYREF
  _BYTE v29[264]; // [rsp+90h] [rbp-128h] BYREF
  unsigned __int64 v30; // [rsp+198h] [rbp-20h]

  v30 = __readfsqword(0x28u);
  strcpy(v24, "%63s");
  fwrite(ptr: "Input your flag: ", size: 1u, n: 0x11u, s: stdout);
  fflush(stream: stdout);
  if ( (unsigned int)__isoc99_scanf(a1: v24, a2: s) == 1 && (unsigned int)strlen(s) == 40 )
  {
    v25[0] = 19;
    v25[1] = 55;
    v25[2] = -34;
    v25[3] = -83;
    v25[4] = -66;
    v25[5] = -17;
    v25[6] = -64;
    v25[7] = -34;
    for ( i = 0; i != 256; ++i )
      v29[i] = i;
    v5 = v29;
    LOBYTE(v6) = 66;
    for ( j = 0; j != 256; ++j )
    {
      v8 = *v5;
      v6 = (unsigned __int8)(v25[j & 7] + v6 + *v5 - 98);
      v9 = &v29[v6];
      *v5 = *v9;
      *v9 = v8;
      ++v5;
    }
    for ( k = 0; k != 40; ++k )
      v27[k] = s[k];
    v11 = 8;
    LOBYTE(v12) = 29;
    LOBYTE(v13) = 0;
    do
    {
      v13 = (unsigned __int8)(v13 + 1);
      v14 = &v29[v13];
      v15 = *v14;
      v12 = (unsigned __int8)(v13 + v12 + *v14);
      v16 = &v29[v12];
      *v14 = *v16;
      *v16 = v15;
      --v11;
    }
    while ( v11 != 0 );
    v17 = v27;
    do
    {
      v18 = *v17;
      v13 = (unsigned __int8)(v13 + 1);
      v19 = &v29[v13];
      v20 = *v19;
      v12 = (unsigned __int8)(v13 + v12 + *v19);
      v21 = &v29[v12];
      *v19 = *v21;
      *v21 = v20;
      *v17++ = v29[(unsigned __int8)(v20 + *v19 + 55)] ^ v18;
    }
    while ( v17 != &v28 );
    v22 = 0;
    while ( v27[v22] == OOOOOO0O00O0000OO00O00O0OOO00O0000OO_0[v22] )
    {
      if ( ++v22 == 40 )
      {
        v23 = "correct";
        goto LABEL_21;
      }
    }
    v23 = "wrong";
LABEL_21:
    puts(s: v23);
  }
  else
  {
    puts(s: "wrong");
  }
  return 0;
}
````

这里一眼看出是rc4。而且最终还是用明文异或一串密钥流来得到密文，所以不用管有没有魔改直接动调，随便输入一个长度够的字符串，断下来之后把这个字符串修改为密文。然后在加密完之后断下来，就可以得到flag了![flag](images/flag.png)