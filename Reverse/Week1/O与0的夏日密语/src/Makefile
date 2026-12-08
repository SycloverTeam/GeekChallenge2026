# -fno-tree-vectorize 关闭自动向量化，避免 box[i]=i 被编译成 SIMD(__m128i) 导致反编译丑
# MSVC 等价: cl /O2 /Qvec- chal.c
CFLAGS ?= -O2 -fno-tree-vectorize -Wall

chal: chal.c
	gcc $(CFLAGS) -o chal chal.c

clean:
	rm -f chal

.PHONY: clean
