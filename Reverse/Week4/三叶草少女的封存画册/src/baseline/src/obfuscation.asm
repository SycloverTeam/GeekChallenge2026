option casemap:none

.code

EXTERN anti_debug_environment:PROC
EXTERN anti_debug_crt_tripwire:PROC
EXTERN anti_debug_port:PROC
EXTERN anti_debug_exception:PROC
EXTERN anti_debug_timing:PROC
EXTERN register_key_callback:PROC

PUBLIC thunk_environment
PUBLIC thunk_crt_tripwire
PUBLIC thunk_port
PUBLIC thunk_exception
PUBLIC thunk_timing
PUBLIC register_thunk
PUBLIC PakUnpacker_KeyReady

; Jump-over bytes intentionally make linear disassembly noisy.
thunk_crt_tripwire PROC
    mov rax, OFFSET anti_debug_crt_tripwire
    push rax
    ret
    db 0E8h, 01h, 0CCh, 0Fh, 0B6h, 0A1h, 02h
thunk_crt_tripwire ENDP

thunk_environment PROC
    jmp anti_debug_environment
    db 056h, 00fh, 086h, 0a6h, 0d6h, 057h, 0feh, 043h
thunk_environment ENDP

thunk_port PROC
    push r10
    pop r10
    xor r11d, r11d
    sub r11d, r11d
    jmp anti_debug_port
thunk_port ENDP

thunk_exception PROC
    lea rax, [rsp-5DF0FFFFh]
    lea rsp, [rax+5DF0FFFFh]
    jmp anti_debug_exception
thunk_exception ENDP

; Use a 64-bit register for the target: the image is above the 32-bit range.
thunk_timing PROC
    mov rax, OFFSET anti_debug_timing
    push rax
    ret
thunk_timing ENDP

register_thunk PROC
    jmp register_key_callback
    db 0f1h, 0c1h, 0f1h, 0c1h, 0f1h, 0c1h
register_thunk ENDP

; Deliberate dynamic-analysis port: RCX points to the 32-byte derived key.
PakUnpacker_KeyReady PROC
    nop
    ret
PakUnpacker_KeyReady ENDP

END
