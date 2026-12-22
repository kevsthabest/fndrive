; PROBE v5: COPY's exact handle sequence, markers on COM1.
org 100h
start:
        mov     si, msg1
        call    puts
        ; fdout = create dst (3Ch) FIRST, like devopen(dst)
        mov     dx, fname2
        mov     cx, 0
        mov     ah, 3Ch
        int     21h
        call    report
        jc      done
        mov     [hdst], ax
        ; fdin = open src (3Dh)
        mov     dx, fname
        mov     al, 0
        mov     ah, 3Dh
        int     21h
        call    report
        jc      done
        mov     [hsrc], ax
        ; getftime src (5700h)
        mov     bx, ax
        mov     ax, 5700h
        int     21h
        call    report
        jc      done
        ; filelength: lseek src END
        mov     bx, [hsrc]
        mov     ax, 4202h
        mov     cx, 0
        mov     dx, 0
        int     21h
        call    report
        jc      done
        ; lseek src back to 0
        mov     bx, [hsrc]
        mov     ax, 4200h
        mov     cx, 0
        mov     dx, 0
        int     21h
        call    report
        jc      done
        ; lseek dst to 32 SET
        mov     bx, [hdst]
        mov     ax, 4200h
        mov     cx, 0
        mov     dx, 32
        int     21h
        call    report
        jc      done
        ; truncate dst: write CX=0
        mov     bx, [hdst]
        mov     cx, 0
        mov     ah, 40h
        int     21h
        call    report
        jc      done
        ; lseek dst to 0
        mov     bx, [hdst]
        mov     ax, 4200h
        mov     cx, 0
        mov     dx, 0
        int     21h
        call    report
        jc      done
done:
        mov     si, msg2
        call    puts
        mov     ax, 4C00h
        int     21h
report:                         ; print AX + CF
        push    ax
        push    bx
        push    dx
        mov     bx, ax
        mov     si, s_ax
        call    puts
        mov     ax, bx
        shr     ax, 12
        call    hex1
        mov     ax, bx
        shr     ax, 8
        call    hex1
        mov     ax, bx
        shr     ax, 4
        call    hex1
        mov     ax, bx
        call    hex1
        mov     si, s_sp
        call    puts
        jc      .cf1
        mov     si, s_cf0
        call    puts
        jmp     .out
.cf1:   mov     si, s_cf1
        call    puts
.out:   pop     dx
        pop     bx
        pop     ax
        ret
hex1:
        and     al, 0Fh
        add     al, '0'
        cmp     al, '9'
        jbe     .p
        add     al, 7
.p:     call    putc
        ret
puts:
        lodsb
        test    al, al
        jz      .done
        call    putc
        jmp     puts
.done:  ret
putc:
        push    dx
        mov     dx, 3F8h
        out     dx, al
        pop     dx
        ret
msg1    db "PROBE START", 13, 10, 0
msg2    db "PROBE END", 13, 10, 0
s_ax    db "AX=", 0
s_sp    db " ", 0
s_cf0   db "CF=0", 13, 10, 0
s_cf1   db "CF=1", 13, 10, 0
fname   db "N:\HELLO.TXT", 0
fname2  db "N:\PRB.TXT", 0
hsrc    dw 0
hdst    dw 0
