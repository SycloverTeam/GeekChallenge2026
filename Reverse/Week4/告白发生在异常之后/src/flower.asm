OPTION CASEMAP:NONE

_TEXT SEGMENT

; unsigned flower_identity(unsigned value)
;
; The taken branches skip one-byte CALL/JMP prefixes.  Static disassembly may
; create overlapping junk instructions on the impossible fall-through edges.
; Undefining this small function and recreating the real branch targets as code
; is enough to recover the identity operation.
PUBLIC flower_identity
flower_identity PROC
    mov eax, ecx

    xor r10d, r10d
    test r10d, r10d
    jz SHORT petal_one
    db 0E8h
petal_one:
    add eax, 0

    xor r11d, r11d
    test r11d, r11d
    jz SHORT petal_two
    db 0E9h
petal_two:
    mov eax, eax
    ret
flower_identity ENDP

_TEXT ENDS
END
