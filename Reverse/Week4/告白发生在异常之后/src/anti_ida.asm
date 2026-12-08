OPTION CASEMAP:NONE

IFNDEF ANTI_BLOCK_COUNT
ANTI_BLOCK_COUNT EQU 1280
ENDIF

; Each repetition contributes many valid-looking analysis candidates.  The
; function is retained in the PE but never called by the real program.
ANTI_BLOCK MACRO
    REPT 128
        db 085h, 0C0h, 074h, 008h
        db 0E8h, 000h, 000h, 000h, 000h
        db 058h, 0EBh, 000h, 090h
    ENDM

    cmp eax, 1
    je anti_ida_decoy
ENDM

ANTICODE SEGMENT ALIGN(16) 'CODE'

anti_ida_handler PROTO

; The visible entry has a normal caller, but neither branch names its real
; destination.  The target is reconstructed from the current RIP plus a raw
; same-section delta, so the hidden blocks receive no ordinary code xrefs.
PUBLIC stage_touch
stage_touch PROC
    test edx, edx
    jnz SHORT stage_iv

    call stage_key_anchor
stage_key_anchor:
    pop rax
    mov r8d, hidden_key_patch - stage_key_anchor
    add rax, r8
    jmp rax

stage_iv:
    call stage_iv_anchor
stage_iv_anchor:
    pop rax
    mov r8d, hidden_iv_patch - stage_iv_anchor
    add rax, r8
    jmp rax
stage_touch ENDP

PUBLIC anti_ida_decoy
anti_ida_decoy PROC FRAME:anti_ida_handler
    ; These directives produce a legal but deliberately misleading unwind
    ; description covering the whole large decoy routine.
    .pushframe
    .pushreg rbx
    .pushreg rdi
    .pushreg rsi
    .pushreg rbp
    .endprolog

    xor eax, eax
    REPT ANTI_BLOCK_COUNT
        ANTI_BLOCK
    ENDM
    ret
anti_ida_decoy ENDP

PUBLIC anti_ida_handler
anti_ida_handler PROC FRAME
    .endprolog
    mov eax, 1
    ret
anti_ida_handler ENDP

ALIGN 16

; These blocks deliberately have no PUBLIC symbol, PROC record or direct
; branch.  Their immediate constants are the two 16-byte XOR masks, split into
; qwords so the ANTICODE section contains no obvious mask array or data xref.
hidden_key_patch LABEL BYTE
    mov r8, 0595E767A2E1D1D24h
    xor qword ptr [rcx], r8
    mov r8, 0000004253554010h
    xor qword ptr [rcx+8], r8
    ret

db 0E8h, 074h, 003h, 0EBh, 001h, 0E9h, 090h

hidden_iv_patch LABEL BYTE
    mov r8, 050B235B55223D1Ah
    xor qword ptr [rcx], r8
    mov r8, 1759435326010B2Eh
    xor qword ptr [rcx+8], r8
    ret

ANTICODE ENDS
END
