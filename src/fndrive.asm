; FNDRIVE — network drive letters for the DynaBook (Phase 1, file personality)
;
; A DOS redirector (INT 2Fh AH=11h) that turns FerricNet drive
; sessions into drive letters: the resident core owns no IP code and
; speaks the signed FNDRIVE wire contract (WIRE-CONTRACT-DRAFT.md
; candidate 2) over one FNSTACK TCP stream, exactly as SPEC v0.7
; sections 4-6.1 describe. The transient front end (LOAD / MAP /
; UNMAP / STATUS / UNLOAD / RECONNECT) is the tail of this file and
; is discarded when the core goes resident.
;
; Kernel conventions are the pinned FreeDOS build 2046 ones proven by
; docs/prerequisite-checks.md: registers are live on redirector
; entry, the filename is at SDA+9Eh, the DTA far pointer at SDA+0Ch,
; the SFT arrives in ES:DI (size +11h, position +15h, flags +05h,
; attributes +04h, mode +02h, reference count +00h), and a CDS entry
; is 88 bytes with its flags word at +43h (published here as C000h:
; network + physical). Build 2046 stores SAttr at SDA+24Dh before
; 111Bh. DosRenameTrue receives the secondary path at SDA+11Eh.
; See tests/check_sda.py for the pinned binary evidence.
;
; Safety rules (SPEC 5.1, contract section 2): the core switches to
; its own stack on entry, calls no DOS services from handler
; context, bounds every server wait with an absolute tick budget,
; never replays a frame, and fails the session (15h) rather than
; spinning when the transport dies. No timer-interrupt transmission:
; HEALTH is checked lazily on redirector entry after 540 idle ticks.
;
; Build: nasm -f bin -o FNDRIVE.COM src/fndrive.asm  (see build.py)

        bits 16
        org 100h

; ---------------------------------------------------------------------------
; Constants
; ---------------------------------------------------------------------------

; FNSTACK multiplex (docs/api-contract.md in the fnstack repo)
FN_AH           equ 0D7h
FN_QUERY        equ 00h         ; -> AX=D7FFh BX='NF' CX='TS' DX=0100h
FN_CAPS         equ 01h
FN_REGISTER     equ 02h         ; CX=consumer (2 = FNDRIVE) -> BX token
FN_UNREGISTER   equ 03h
FN_TCP_CONNECT  equ 20h
FN_TCP_SEND     equ 21h
FN_TCP_RECV     equ 22h
FN_TCP_CLOSE    equ 23h
FN_OK           equ 0
FN_WOULDBLOCK   equ 0FF06h
FN_TIMEOUT      equ 0FF07h
FN_PEERCLOSED   equ 0FF09h
FN_LINKFAIL     equ 0FF0Ah
FN_CAPS_NEEDED  equ 0009h       ; registration (bit 0) + TCP (bit 3)

; Wire contract opcodes (section 4)
OP_ATTACH       equ 01h
OP_DETACH       equ 02h
OP_HEALTH       equ 03h
OP_CAPS         equ 04h         ; bulk amendment: capability negotiation
OP_DOPEN        equ 10h
OP_DCREATE      equ 11h
OP_DREAD        equ 12h
OP_DWRITE       equ 13h
OP_DSEEK        equ 14h
OP_DCLOSE       equ 15h
OP_DSTAT        equ 16h
OP_DFIND        equ 17h
OP_DMKDIR       equ 18h
OP_DRMDIR       equ 19h
OP_DREN         equ 1Ah
OP_DDEL         equ 1Bh
OP_DATTR        equ 1Ch
OP_DFREE        equ 1Dh
OP_DSECTOR      equ 1Eh         ; Phase 2 CD raw 2048-byte sector slice
OP_DCDINFO      equ 1Fh         ; Phase 2 CD geometry & TOC metadata

; DOS error codes carried on the wire (contract section 5)
ERR_NOTFOUND    equ 02h
ERR_PATH        equ 03h
ERR_TOOMANY     equ 04h
ERR_DENIED      equ 05h
ERR_STALE       equ 06h
ERR_CURDIR      equ 10h
ERR_NOTSAME     equ 11h
ERR_NOMORE      equ 12h
ERR_WRITEPROT   equ 13h
ERR_NOTREADY    equ 15h
ERR_SEEK        equ 19h
ERR_WRITEFAULT  equ 1Dh
ERR_READFAULT   equ 1Eh
ERR_GENERAL     equ 1Fh
ERR_EXISTS      equ 50h
ERR_INVALID     equ 57h
ERR_DISKFULL    equ 70h

; Private front-end interface: INT 2Fh AH=11h AL=F0h+, BX='FD', CX='RV'
PV_QUERY        equ 0F0h        ; -> AX=0100h, BX=resident segment
PV_MAP          equ 0F1h        ; DS:SI -> {alias ASCIIZ[9], letter}
PV_UNMAP        equ 0F2h        ; DL = letter (0 = A)
PV_STATUS       equ 0F3h        ; ES:DI -> status block (see below)
PV_UNLOAD       equ 0F4h        ; validate + stop owning
PV_RECONNECT    equ 0F5h        ; drop session, re-attach all letters
PV_MAP_CD       equ 0F6h        ; DS:SI -> {alias ASCIIZ[9], letter} (Phase 2 CD)
PV_SIG_BX       equ 4644h       ; 'FD'
PV_SIG_CX       equ 5256h       ; 'RV'

MAX_MAP         equ 4           ; letters per session (contract section 1)
MAX_HANDLES     equ 16          ; open files across all letters
MAP_STRIDE      equ 176         ; mapping record size (see map_table)
MAP_FLAG_CD     equ 02h         ; Phase 2 CD-ROM personality
MAP_FLAG_CHG    equ 04h         ; media changed (cleared on IOCTL 09h read)
CD_STRIDE       equ 24          ; per-slot CD geometry/TOC cache
HND_STRIDE      equ 12          ; handle record size (see hnd_table)
CHUNK           equ 502         ; max DREAD/DWRITE payload per frame
BULK_MAX        equ 32768       ; bulk amendment: max count per request
FLAG_MORE       equ 01h         ; header flags bit: a bulk frame follows
TICKS_DAY       equ 1800B0h     ; BIOS tick wrap (0040:006C modulus)
BUDGET_ATTACH   equ 180         ; contract section 2 budgets, in ticks
BUDGET_XACT     equ 90
BUDGET_CLEAN    equ 18
MAX_PROGRESS    equ 2048        ; bounded successful progress calls
HEALTH_IDLE     equ 540         ; lazy HEALTH cadence in ticks

; SFT field offsets (build 2046, proven by the caller fixtures)
SFT_COUNT       equ 00h
SFT_MODE        equ 02h
SFT_ATTR        equ 04h
SFT_FLAGS       equ 05h
SFT_TIME        equ 0Dh
SFT_DATE        equ 0Fh
SFT_SIZE        equ 11h
SFT_POS         equ 15h

; CDS field offsets (stride 88, proven by the booted probe)
CDS_PATH        equ 00h         ; 67 bytes, "N:\" + current directory
CDS_FLAGS       equ 43h
CDS_PUBLISHED   equ 0C000h      ; network + physical

; SDA offsets (INT 21h AX=5D06h; proven unless noted)
SDA_DTA         equ 0Ch         ; far pointer to current DTA
SDA_PSP         equ 10h         ; current PSP word
SDA_FNAME       equ 9Eh         ; primary filename, ASCIIZ, absolute
SDA_FNAME2      equ 11Eh        ; secondary path, DS:043Eh on build 2046
SDA_XACTION     equ 2DDh        ; extended-open action word
SDA_XATTR       equ 2DFh        ; extended-open attribute word
SDA_XMODE       equ 2E1h        ; extended-open mode word
SDA_FINDATTR    equ 24Dh        ; SAttr, DS:056Dh on build 2046

; FNSTACK 24-byte request block offsets (api-contract.md)
RQ_SIZE         equ 0
RQ_TIMEOUT      equ 2
RQ_LOCALPORT    equ 4
RQ_PEERPORT     equ 6
RQ_PEERIP       equ 8
RQ_DATA         equ 12          ; far pointer, offset then segment
RQ_CAPACITY     equ 16
RQ_ACTUAL       equ 18
RQ_CALLBACK     equ 20

; ---------------------------------------------------------------------------
; Resident entry: the transient loader jumps here first (see bottom).
; ---------------------------------------------------------------------------

        jmp     transient_start

; ---------------------------------------------------------------------------
; Resident data
; ---------------------------------------------------------------------------

old_int2f       dd 0            ; previous INT 2Fh handler
resident_psp    dw 0            ; our PSP segment (== our CS when resident)
sda_seg         dw 0
sda_off         dw 0
cds_seg         dw 0            ; CDS array base (from the List of Lists)
cds_off         dw 0
fn_token        dw 0            ; FNSTACK consumer token (never assumed)
tcp_handle      dw 0            ; FNSTACK stream handle, 0 = none
unloaded        db 0            ; set by PV_UNLOAD: chain everything

; Session state. A failed session stays failed until an explicit MAP
; or RECONNECT (contract section 5): no silent retries inside a
; game's file call.
sess_state      db 0            ; 0 = down, 1 = up, 2 = failed
sess_bulk       db 0            ; bulk amendment negotiated via CAPS
generation      dw 0            ; increments on every fresh session
next_reqid      dd 1            ; frame request IDs, from 1, no wrap
dos_major       db 7
dos_minor       db 0
codepage        dw 437
last_health_lo  dw 0            ; tick of the last HEALTH (low word is
last_health_hi  dw 0            ; enough with the day modulus)

; Configuration handed over by the loader (FNDRIVE.CFG)
server_ip       db 192,168,2,148
server_port     dw 8023
auth_key        times 33 db 0   ; 32 hex chars + NUL, never printed

; FNSTACK request block (one, private to the caller during each call)
fn_req          times 24 db 0

; Frame assembly / receive. Only the 16-byte header is assembled
; here; bodies stream straight from and to the caller's buffers
; (the wire is a byte stream, and a frame was never a single
; FNSTACK call anyway — sends cap at 256 bytes). Reply bodies land
; in body_buf under the name rx_body: a reply only starts arriving
; after the request body has been sent, so the two never coexist,
; and one 512-byte buffer serves both directions.
tx_frame        times 16 db 0
rx_hdr          times 16 db 0
line_buf        times 162 db 0

; Scratch for one transaction
xact_op         db 0
xact_map        db 0            ; wire mapping ID (0 = session/attach)
xact_status     dw 0            ; DOS error when kind = 2
fn_last_code    dw 0            ; result of the most recent FNSTACK call
last_err_fn     dw 0            ; FNSTACK code captured when the session
                                ; died (0 = none recorded)
last_err_op     db 0            ; wire opcode in flight at the time
deadline_lo     dw 0            ; absolute budget bookkeeping
deadline_hi     dw 0
budget_ticks    dw 0
progress_calls  dw 0

; Mapping table: MAX_MAP records of MAP_STRIDE bytes.
;   +0   letter (0 = A, 0FFh = free slot)
;   +1   server mapping ID
;   +2   writable flag from ATTACH
;   +3   flags: bit 0 = CDS published by us
;   +4   hidden count (dword, snapshot from ATTACH / STATUS)
;   +8   alias, ASCIIZ, 9 bytes
;   +17  label, ASCIIZ, 9 bytes (the alias, per the contract)
;   +26  current directory, relative, ASCIIZ, 66 bytes ("" = root)
;   +92  CDS pointer (far) for this letter
;   +96  saved original CDS entry, 80 of 88 bytes (path + flags area
;        is all we change: 67 path bytes + flags word at +43h; the
;        save covers +0..+79 which spans both)
map_table       times MAX_MAP * MAP_STRIDE db 0FFh

; Phase 2 CD-ROM per-slot metadata (MAX_MAP * CD_STRIDE = 96 bytes):
;   +0   total_sectors (dword)
;   +4   leadout_lba   (dword)
;   +8   head_lba      (dword, updated by SEEK / READ LONG)
;   +12  track1_lba    (dword)
;   +16  first_track   (byte)
;   +17  last_track    (byte)
;   +18  track1_adr    (byte, 0x14 for Mode 1 data track)
;   +19  reserved      (byte)
;   +20  pad           (dword)
cd_table        times MAX_MAP * CD_STRIDE db 0

; Synthetic DOS CD-ROM character device header returned by 1501h / IOCTL 00h.
cd_dev_hdr:
        dd      0FFFFFFFFh              ; next device driver
        dw      0C800h                  ; char device, IOCTL, open/close, removable
        dw      cd_dev_stub             ; strategy routine
        dw      cd_dev_stub             ; interrupt routine
        db      'FNCD0001'              ; 8-byte device name
        dw      0                       ; reserved
        db      0                       ; drive letter (0 = assigned by MSCDEX)
        db      1                       ; number of units
cd_dev_stub:
        retf

; Open-handle table: MAX_HANDLES records of HND_STRIDE bytes.
;   +0   SFT segment (0 = free)
;   +2   SFT offset
;   +4   server handle (dword)
;   +8   mapping slot index
;   +9   access (0 read, 1 write, 2 read/write)
;   +10  reserved
hnd_table       times MAX_HANDLES * HND_STRIDE db 0

; Private stack. Redirector entry switches here so the caller's
; stack (often a game's) is never consumed by the session engine.
; The deepest chain (dispatch -> read/write/mscdex -> xact -> transport ->
; budget -> ticks) needs well under 200 bytes; 896 leaves >4x margin
; while keeping the Phase 1+2 resident image inside the 12 KB budget.
handler_busy    db 0
caller_eax      dd 0
stack_area      times 896 db 0
stack_top:

saved_sp        dw 0            ; kept adjacent: saved_sp/saved_ss
saved_ss        dw 0            ; form a far pointer to the frame
frame_copy      times 26 db 0   ; resident copy of the saved frame

; Saved-register frame layout on the caller's stack after the entry
; stub's pushes (pusha, then DS, then ES):
;   [SP+0] ES [SP+2] DS [SP+4] DI [SP+6] SI [SP+8] BP [SP+10] saved SP
;   [SP+12] BX [SP+14] DX [SP+16] CX [SP+18] AX [SP+20] IP
;   [SP+22] CS [SP+24] FLAGS
; The stub copies this frame into frame_copy before switching to
; the private stack, and writes it back before restoring: the
; caller's SS is usually a different segment from ours (a game's),
; so [SS:BX] addressing from the private stack would read the
; wrong segment entirely. All worker access goes through the copy.
FR_ES           equ 0
FR_DS           equ 2
FR_DI           equ 4
FR_SI           equ 6
FR_BP           equ 8
FR_BX           equ 12
FR_DX           equ 14
FR_CX           equ 16
FR_AX           equ 18
FR_FLAGS        equ 24

; ---------------------------------------------------------------------------
; INT 2Fh handler
; ---------------------------------------------------------------------------

int2f_handler:
        cmp     ah, 11h
        je      .redir
        cmp     ah, 15h
        je      .mscdex
        jmp     far [cs:old_int2f]
.mscdex:
        cmp     byte [cs:unloaded], 0
        jne     .chain
        cli
        cmp     byte [cs:handler_busy], 0
        jne     .chain
        mov     byte [cs:handler_busy], 1
        mov     [cs:caller_eax], eax
        cld
        pusha
        push    ds
        push    es
        mov     [cs:saved_ss], ss
        mov     [cs:saved_sp], sp
        call    frame_capture
        push    cs
        pop     ds
        mov     ss, [cs:resident_psp]
        mov     sp, stack_top
        sti
        call    mscdex_dispatch
        cli
        call    frame_writeback
        mov     ss, [cs:saved_ss]
        mov     sp, [cs:saved_sp]
        pop     es
        pop     ds
        mov     eax, [cs:caller_eax]
        mov     byte [cs:handler_busy], 0
        popa
        iret
.redir:
        cmp     byte [cs:unloaded], 0
        jne     .chain
        cmp     al, 0F0h
        jae     .private
        cmp     al, 00h
        je      .install_check
        ; Ownership is decided per function class inside the worker;
        ; the stub just switches stacks and lets it chain from there
        ; when the call is not ours. Push order is pusha, DS, ES so
        ; the saved frame matches the FR_* layout above.
        cli
        cmp     byte [cs:handler_busy], 0
        jne     .chain
        mov     byte [cs:handler_busy], 1
        mov     [cs:caller_eax], eax
        cld
        pusha
        push    ds
        push    es
        mov     [cs:saved_ss], ss
        mov     [cs:saved_sp], sp
        call    frame_capture
        push    cs
        pop     ds
        mov     ss, [cs:resident_psp]
        mov     sp, stack_top
        sti
        call    redir_dispatch
        cli
        call    frame_writeback
        mov     ss, [cs:saved_ss]
        mov     sp, [cs:saved_sp]
        pop     es
        pop     ds
        mov     eax, [cs:caller_eax]
        mov     byte [cs:handler_busy], 0
        popa
        iret

.install_check:
        ; AX=1100h: a redirector is installed. (Drives we do not own
        ; still chain per function below; presence is global.)
        mov     al, 0FFh
        iret

.private:
        cmp     bx, PV_SIG_BX
        jne     .chain
        cmp     cx, PV_SIG_CX
        jne     .chain
        cmp     byte [cs:unloaded], 0
        jne     .chain
        ; Front-end calls run in the caller's foreground context on
        ; the caller's stack: they may take time (a session attach)
        ; but they never call DOS from here either — FNSTACK only.
        ; Same push order as the redirector path (see the FR_* layout).
        cli
        cmp     byte [cs:handler_busy], 0
        jne     .chain
        mov     byte [cs:handler_busy], 1
        mov     [cs:caller_eax], eax
        cld
        pusha
        push    ds
        push    es
        mov     [cs:saved_ss], ss
        mov     [cs:saved_sp], sp
        call    frame_capture
        push    cs
        pop     ds
        mov     ss, [cs:resident_psp]
        mov     sp, stack_top
        sti
        call    private_dispatch
        cli
        call    frame_writeback
        mov     ss, [cs:saved_ss]
        mov     sp, [cs:saved_sp]
        pop     es
        pop     ds
        mov     eax, [cs:caller_eax]
        mov     byte [cs:handler_busy], 0
        popa
        iret
.chain:
        jmp     far [cs:old_int2f]

; Chain to the previous handler with the caller's original registers:
; used by the dispatch when a function is not ours. The saved frame
; is still on the caller's stack; restore it and jump.
chain_onward:
        cli
        call    frame_writeback
        mov     ss, [saved_ss]
        mov     sp, [saved_sp]
        pop     es
        pop     ds
        mov     eax, [cs:caller_eax]
        mov     byte [cs:handler_busy], 0
        popa
        ; Restore the caller's direction and arithmetic flags for chaining.
        push    bp
        mov     bp, sp
        push    word [ss:bp+6]
        and     word [ss:bp-2], 0FCFFh
        popf
        pop     bp
        jmp     far [cs:old_int2f]

; frame_capture / frame_writeback: copy the 26-byte saved frame
; between the caller's stack (saved_sp/saved_ss far pointer) and
; the resident frame_copy. Capture runs on the caller's stack
; before the switch; writeback runs on the private stack before
; the restore. Both preserve all registers they use.
frame_capture:
        push    cx
        push    si
        push    di
        push    ds
        push    es
        lds     si, [cs:saved_sp]  ; saved_sp/saved_ss = far pointer
        push    cs
        pop     es
        mov     di, frame_copy
        mov     cx, 13
        rep     movsw
        pop     es
        pop     ds
        pop     di
        pop     si
        pop     cx
        ret

frame_writeback:
        push    cx
        push    si
        push    di
        push    ds
        push    es
        mov     si, frame_copy
        les     di, [cs:saved_sp]
        mov     cx, 13
        rep     movsw
        pop     es
        pop     ds
        pop     di
        pop     si
        pop     cx
        ret

; Frame accessors. The worker reads inputs and writes results in
; frame_copy so the exit path is a plain writeback + restore + IRET.
%macro FRGET 2                  ; reg16, frame offset -> live reg
        mov     %1, [frame_copy+%2]
%endmacro
%macro FRPUT 2                  ; frame offset, reg16/value -> frame
        mov     [frame_copy+%1], %2
%endmacro

; frame_set_error: AX = DOS error code -> CF set in the frame, AX set.
frame_set_error:
        FRPUT   FR_AX, ax
        or      word [frame_copy+FR_FLAGS], 1
        ret

; frame_set_ok: clear CF in the frame.
frame_set_ok:
        and     word [frame_copy+FR_FLAGS], 0FFFEh
        ret

; ---------------------------------------------------------------------------
; BIOS tick helpers. The tick count lives at 0040:006C (dword) and
; wraps at TICKS_DAY. Elapsed math is done modulo the day so a
; transaction spanning midnight still gets its true budget.
; ---------------------------------------------------------------------------

; now_ticks -> DX:AX = current tick count
now_ticks:
        push    ds
        xor     ax, ax
        mov     ds, ax
        mov     ax, [006Ch]
        mov     dx, [006Eh]
        pop     ds
        ret

; budget_start: AX = ticks allowed. Records the start and arms the
; per-transaction progress-call cap.
budget_start:
        mov     [budget_ticks], ax
        mov     word [progress_calls], 0
        call    now_ticks
        mov     [deadline_lo], ax
        mov     [deadline_hi], dx
        ret

; budget_remaining -> AX = ticks left (0 when expired), CF set if expired
budget_remaining:
        call    now_ticks
        sub     ax, [deadline_lo]
        sbb     dx, [deadline_hi]
        ; DX:AX = elapsed, modulo day: if >= TICKS_DAY subtract a day
        ; (handles the wrap exactly once; budgets are << a day)
        cmp     dx, 018h
        jb      .mod_done
        ja      .mod_sub
        cmp     ax, 0B0h
        jb      .mod_done
.mod_sub:
        sub     ax, 0B0h
        sbb     dx, 018h
.mod_done:
        cmp     dx, 0
        jne     .expired        ; elapsed >= 65536 ticks >> any budget
        cmp     ax, [budget_ticks]
        jae     .expired
        mov     bx, [budget_ticks]
        sub     bx, ax
        mov     ax, bx          ; AX = remaining (>= 1 here)
        clc
        ret
.expired:
        xor     ax, ax
        stc
        ret

; ---------------------------------------------------------------------------
; FNSTACK transport. All calls go through the 24-byte request block.
; Interrupts stay enabled; no DOS services are touched.
; ---------------------------------------------------------------------------

; fn_call: AL = function. DS:SI = fn_req (DS is resident here).
; Returns AX = 0 on success or the FFxx error. Preserves all but AX.
fn_call:
        mov     ah, FN_AH
        int     2Fh
        ; Every FNSTACK result lands here first, so sess_fail can
        ; retain the code that killed the session before cleanup
        ; makes more calls and overwrites it.
        mov     [fn_last_code], ax
        ret

; tcp_send_all: DS:SI -> bytes, CX = count.
; Sends in <=256-byte calls, continuing after FF06h while the budget
; lasts (contract section 2: FF06h permits a bounded continuation of
; the pending operation only). Returns CF clear on success; on
; failure AX = FNSTACK error (or FN_TIMEOUT when the budget ran out)
; and the session must be considered dead by the caller.
; tcp_send_far is the same engine with an ES:SI source: a bulk write
; streams its frames straight out of the caller's DTA, which does
; not live in the resident segment.
tcp_send_all:
        mov     [tcp_send_seg], ds
        jmp     tcp_send_core
tcp_send_far:
        mov     [tcp_send_seg], es
        ; fall through
tcp_send_core:
        push    bx
        push    cx
        push    dx
        push    si
        push    di
.send_loop:
        test    cx, cx
        jz      .done_ok
        ; one call: min(remaining, 256)
        mov     di, cx          ; DI = remaining total
        cmp     di, 256
        jbe     .chunk_ok
        mov     di, 256
.chunk_ok:
        call    budget_remaining
        jc      .budget_out
        mov     word [fn_req+RQ_SIZE], 24
        mov     [fn_req+RQ_TIMEOUT], ax
        mov     word [fn_req+RQ_LOCALPORT], 0
        mov     word [fn_req+RQ_PEERPORT], 0
        mov     dword [fn_req+RQ_PEERIP], 0
        mov     [fn_req+RQ_DATA], si
        mov     ax, [tcp_send_seg]
        mov     [fn_req+RQ_DATA+2], ax
        mov     [fn_req+RQ_CAPACITY], di
        mov     word [fn_req+RQ_ACTUAL], 0
        mov     dword [fn_req+RQ_CALLBACK], 0
        push    cx
        push    si
        mov     si, fn_req
        mov     bx, [fn_token]
        mov     cx, [tcp_handle]
        mov     al, FN_TCP_SEND
        call    fn_call
        pop     si
        pop     cx
        ; A data timeout resumes this exact byte range (contract
        ; section 2, as amended 2026-12-17). The original budget
        ; still applies: the deadline and progress cap bound it.
        cmp     ax, FN_TIMEOUT
        je      .would_block
        cmp     ax, FN_WOULDBLOCK
        je      .would_block
        test    ax, ax
        jnz     .fail
        mov     ax, [fn_req+RQ_ACTUAL]
        test    ax, ax
        jz      .would_block    ; zero progress counts as would-block
        add     si, ax
        sub     cx, ax
        inc     word [progress_calls]
        cmp     word [progress_calls], MAX_PROGRESS
        jae     .budget_out
        jmp     .send_loop
.would_block:
        inc     word [progress_calls]
        cmp     word [progress_calls], MAX_PROGRESS
        jae     .budget_out
        call    budget_remaining
        jc      .budget_out
        jmp     .send_loop
.done_ok:
        clc
        jmp     .out
.budget_out:
        mov     ax, FN_TIMEOUT
.fail:
        stc
.out:
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; tcp_recv_exact: ES:DI -> buffer, CX = count.
; Reads exactly count bytes, at most 256 per FNSTACK call, advancing
; only by the successful actual count. Same failure contract as
; tcp_send_all.
tcp_recv_exact:
        push    bx
        push    cx
        push    dx
        push    si
        push    di
.recv_loop:
        test    cx, cx
        jz      .done_ok
        call    budget_remaining
        jc      .budget_out
        ; DX is computed after the budget call on purpose:
        ; budget_remaining clobbers DX (and AX/BX) with its tick
        ; math, so a chunk size computed before it would be lost.
        mov     dx, cx          ; DX = remaining total
        cmp     dx, 256
        jbe     .chunk_ok
        mov     dx, 256
.chunk_ok:
        mov     word [fn_req+RQ_SIZE], 24
        mov     [fn_req+RQ_TIMEOUT], ax
        mov     word [fn_req+RQ_LOCALPORT], 0
        mov     word [fn_req+RQ_PEERPORT], 0
        mov     dword [fn_req+RQ_PEERIP], 0
        mov     [fn_req+RQ_DATA], di
        mov     [fn_req+RQ_DATA+2], es
        mov     [fn_req+RQ_CAPACITY], dx
        mov     word [fn_req+RQ_ACTUAL], 0
        mov     dword [fn_req+RQ_CALLBACK], 0
        push    cx
        push    si
        mov     si, fn_req
        mov     bx, [fn_token]
        mov     cx, [tcp_handle]
        mov     al, FN_TCP_RECV
        call    fn_call
        pop     si
        pop     cx
        ; A data timeout resumes this exact byte range (contract
        ; section 2, as amended 2026-12-17). The original budget
        ; still applies: the deadline and progress cap bound it.
        cmp     ax, FN_TIMEOUT
        je      .would_block
        cmp     ax, FN_WOULDBLOCK
        je      .would_block
        test    ax, ax
        jnz     .fail
        mov     ax, [fn_req+RQ_ACTUAL]
        test    ax, ax
        jz      .would_block
        add     di, ax
        sub     cx, ax
        inc     word [progress_calls]
        cmp     word [progress_calls], MAX_PROGRESS
        jae     .budget_out
        jmp     .recv_loop
.would_block:
        inc     word [progress_calls]
        cmp     word [progress_calls], MAX_PROGRESS
        jae     .budget_out
        call    budget_remaining
        jc      .budget_out
        jmp     .recv_loop
.done_ok:
        clc
        jmp     .out
.budget_out:
        mov     ax, FN_TIMEOUT
.fail:
        stc
.out:
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; ---------------------------------------------------------------------------
; Session engine
; ---------------------------------------------------------------------------

; sess_fail: the transport or the peer broke the contract. Invalidate
; the generation before cleanup (contract section 2): local handles
; and searches die here, the stream is closed best-effort, and the
; session stays failed until an explicit MAP or RECONNECT.
sess_fail:
        ; Retain why the session died before cleanup overwrites
        ; the evidence. STATUS surfaces these two values; they are
        ; the difference between "budget timeout" and "link down"
        ; when a hardware run ends in a failed session.
        push    ax
        mov     ax, [fn_last_code]
        mov     [last_err_fn], ax
        mov     al, [xact_op]
        mov     [last_err_op], al
        pop     ax
        mov     byte [sess_state], 2
        mov     byte [sess_bulk], 0
        inc     word [generation]
        push    ax
        push    bx
        push    cx
        xor     ax, ax
        mov     bx, hnd_table
        mov     cx, MAX_HANDLES * HND_STRIDE
.clear_hnd:
        mov     [bx], al
        inc     bx
        loop    .clear_hnd
        pop     cx
        pop     bx
        pop     ax
        ; fall through to sess_close_stream

; sess_close_stream: best-effort FNSTACK close under the cleanup
; budget. Never fails visibly.
sess_close_stream:
        cmp     word [tcp_handle], 0
        je      .none
        push    ax
        push    bx
        push    cx
        push    si
        mov     ax, BUDGET_CLEAN
        call    budget_start
        call    budget_remaining
        jc      .skip
        mov     word [fn_req+RQ_SIZE], 24
        mov     [fn_req+RQ_TIMEOUT], ax
        mov     word [fn_req+RQ_LOCALPORT], 0
        mov     word [fn_req+RQ_PEERPORT], 0
        mov     dword [fn_req+RQ_PEERIP], 0
        mov     dword [fn_req+RQ_DATA], 0
        mov     word [fn_req+RQ_CAPACITY], 0
        mov     word [fn_req+RQ_ACTUAL], 0
        mov     dword [fn_req+RQ_CALLBACK], 0
        mov     si, fn_req
        mov     bx, [fn_token]
        mov     cx, [tcp_handle]
        mov     al, FN_TCP_CLOSE
        call    fn_call
.skip:
        mov     word [tcp_handle], 0
        pop     si
        pop     cx
        pop     bx
        pop     ax
.none:
        ret

; recv_line: read one CRLF-terminated line into line_buf.
; Returns AX = line length including CRLF, or CF set on transport
; failure / overlength (contract: at most 160 bytes including CRLF).
recv_line:
        push    bx
        push    cx
        push    di
        push    es
        mov     bx, line_buf
        xor     cx, cx          ; bytes so far
.byte_loop:
        cmp     cx, 160
        jae     .too_long
        push    bx
        push    cx
        push    ds
        pop     es
        mov     di, bx
        mov     cx, 1
        call    tcp_recv_exact
        pop     cx
        pop     bx
        jc      .fail
        inc     cx
        cmp     byte [bx], 0Ah
        je      .done
        inc     bx
        jmp     .byte_loop
.done:
        ; CX includes the LF; the byte before it must be CR.
        cmp     cx, 2
        jb      .fail
        cmp     byte [bx-1], 0Dh
        jne     .fail
        mov     ax, cx
        clc
        jmp     .out
.too_long:
.fail:
        stc
.out:
        pop     es
        pop     di
        pop     cx
        pop     bx
        ret

; send_crlf_line: DS:SI = ASCIIZ text without CRLF; sends text + CRLF.
send_crlf_line:
        push    ax
        push    cx
        push    si
        xor     cx, cx
.len:
        cmp     byte [si], 0
        je      .go
        inc     si
        inc     cx
        jmp     .len
.go:
        pop     si
        push    si
        call    tcp_send_all
        jc      .out
        push    ds
        pop     es
        mov     word [line_buf], 0A0Dh
        mov     si, line_buf
        mov     cx, 2
        call    tcp_send_all
.out:
        pop     si
        pop     cx
        pop     ax
        ret

; expect_line: DS:SI = expected ASCIIZ (without CRLF). Reads a line
; and compares exactly. CF set on mismatch or transport failure.
expect_line:
        push    ax
        push    bx
        push    cx
        push    si
        push    di
        call    recv_line
        jc      .out
        mov     di, line_buf
.cmp_loop:
        mov     al, [si]
        test    al, al
        jz      .tail
        cmp     al, [di]
        jne     .fail
        inc     si
        inc     di
        jmp     .cmp_loop
.tail:
        cmp     word [di], 0A0Dh
        jne     .fail
        clc
        jmp     .out
.fail:
        stc
.out:
        pop     di
        pop     si
        pop     cx
        pop     bx
        pop     ax
        ret

; expect_200: reads a line and requires it to start with "200 ".
expect_200:
        push    ax
        push    bx
        call    recv_line
        jc      .out
        cmp     word [line_buf], '20'   ; '2','0' little-endian word
        jne     .fail
        cmp     byte [line_buf+2], '0'
        jne     .fail
        cmp     byte [line_buf+3], ' '
        jne     .fail
        clc
        jmp     .out
.fail:
        stc
.out:
        pop     bx
        pop     ax
        ret

; sess_establish: connect and run the line phase (contract section
; 1). Expects the configuration (server, key) already in resident
; data. On success sess_state = 1 and next_reqid resets to 1; on any
; failure the stream is closed and AX = a DOS error code.
sess_establish:
        push    bx
        push    cx
        push    dx
        push    si
        push    di
        cmp     byte [sess_state], 1
        je      .already
        mov     ax, BUDGET_ATTACH
        call    budget_start
        ; --- TCP connect, repeating after FF06h within the budget ---
.connect:
        call    budget_remaining
        jc      .err_timeout
        mov     word [fn_req+RQ_SIZE], 24
        mov     [fn_req+RQ_TIMEOUT], ax
        mov     word [fn_req+RQ_LOCALPORT], 0
        mov     ax, [server_port]
        mov     [fn_req+RQ_PEERPORT], ax
        mov     eax, [server_ip]
        mov     [fn_req+RQ_PEERIP], eax
        mov     dword [fn_req+RQ_DATA], 0
        mov     word [fn_req+RQ_CAPACITY], 0
        mov     word [fn_req+RQ_ACTUAL], 0
        mov     dword [fn_req+RQ_CALLBACK], 0
        mov     si, fn_req
        mov     bx, [fn_token]
        mov     al, FN_TCP_CONNECT
        call    fn_call
        cmp     ax, FN_WOULDBLOCK
        je      .connect
        test    ax, ax
        jnz     .err_transport
        mov     [tcp_handle], cx
        ; --- banner: refuse anything but the drive banner, before
        ; any credential is sent (contract section 1 step 1) ---
        mov     si, str_banner
        call    expect_line
        jc      .err_refused
        ; --- AUTH test <key> ---
        mov     di, line_buf
        mov     si, str_auth
        call    strcpy_di
        mov     si, auth_key
        call    strcat_di
        mov     si, line_buf
        call    send_crlf_line
        jc      .err_transport2
        call    expect_200
        jc      .err_refused
        ; --- ROLE ---
        mov     si, str_role
        call    send_crlf_line
        jc      .err_transport2
        call    expect_200
        jc      .err_refused
        ; --- DRIVE 1 <major> <minor> <codepage> ---
        mov     di, line_buf
        mov     si, str_drive
        call    strcpy_di
        movzx   ax, byte [dos_major]
        call    strcat_dec
        mov     byte [di], ' '
        inc     di
        mov     byte [di], 0
        movzx   ax, byte [dos_minor]
        call    strcat_dec
        mov     byte [di], ' '
        inc     di
        mov     byte [di], 0
        mov     ax, [codepage]
        call    strcat_dec
        mov     si, line_buf
        call    send_crlf_line
        jc      .err_transport2
        mov     si, str_drive_ok
        call    expect_line
        jc      .err_refused
        mov     byte [sess_state], 1
        mov     dword [next_reqid], 1
        inc     word [generation]
        ; Bulk negotiation belongs to session setup, before the
        ; first ATTACH (bulk amendment, contract section 3): every
        ; MAP and RECONNECT funnels through here, so both get it.
        call    caps_negotiate
        cmp     byte [sess_state], 1
        jne     .err_transport2   ; a CAPS attempt that killed the
                                  ; transport killed the session —
                                  ; there is no classic mode on a
                                  ; dead stream to fall back to
        call    now_ticks
        mov     [last_health_lo], ax
        mov     [last_health_hi], dx
        xor     ax, ax
        jmp     .out
.already:
        xor     ax, ax
        jmp     .out
.err_timeout:
        mov     ax, ERR_NOTREADY
        jmp     .fail
.err_transport:
        mov     ax, ERR_NOTREADY
        jmp     .fail
.err_transport2:
        mov     ax, ERR_NOTREADY
        jmp     .fail_close
.err_refused:
        mov     ax, ERR_DENIED
.fail_close:
        push    ax
        call    sess_close_stream
        pop     ax
.fail:
        mov     byte [sess_state], 2
.out:
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; strcpy_di: DS:SI ASCIIZ -> DS:DI, leaving DI on the NUL so a
; following strcat_di appends in place.
strcpy_di:
        push    ax
        push    si
.loop:
        mov     al, [si]
        mov     [di], al
        inc     si
        inc     di
        test    al, al
        jnz     .loop
        dec     di              ; DI back on the NUL
        pop     si
        pop     ax
        ret

; strcat_di: append DS:SI ASCIIZ at ES:DI (DI points at the NUL).
strcat_di:
        push    ax
        push    si
.loop:
        mov     al, [si]
        mov     [di], al
        inc     si
        inc     di
        test    al, al
        jnz     .loop
        dec     di              ; DI back on the NUL
        pop     si
        pop     ax
        ret

; strcat_dec: append AX as unsigned decimal at ES:DI (on the NUL).
strcat_dec:
        push    ax
        push    bx
        push    cx
        push    dx
        xor     cx, cx
        mov     bx, 10
.digits:
        xor     dx, dx
        div     bx
        push    dx
        inc     cx
        test    ax, ax
        jnz     .digits
.emit:
        pop     dx
        add     dl, '0'
        mov     [di], dl
        inc     di
        loop    .emit
        mov     byte [di], 0
        pop     dx
        pop     cx
        pop     bx
        pop     ax
        ret

str_banner      db "220 FERRICNET DRIVE 1", 0
str_auth        db "AUTH test ", 0
str_role        db "ROLE", 0
str_drive       db "DRIVE 1 ", 0
str_drive_ok    db "200 DRIVE 1", 0

; ---------------------------------------------------------------------------
; xact: one request/response exchange (contract sections 2-3).
;
; In:  AL = opcode, AH = wire mapping ID
;      DS:SI = request body, CX = body length (<= 512)
;      DX = budget in ticks
;      rx_target (below) = where the reply body lands (default rx_body)
; Out: CF clear: CX = reply body length, body at rx_target
;      CF set:   AX = DOS error code (already mapped; a transport
;                failure also fails the session)
; ---------------------------------------------------------------------------

rx_target_off   dw rx_body
rx_target_seg   dw 0            ; 0 = resident DS

xact:
        push    bx
        push    dx
        push    si
        push    di
        push    es
        mov     [xact_op], al
        mov     [xact_map], ah
        cmp     byte [sess_state], 1
        jne     .no_session
        ; --- build the 16-byte header; the body stays in the
        ; caller's buffer and streams after it ---
        mov     di, tx_frame
        mov     word [di], 'FD'
        mov     byte [di+2], 1
        mov     [di+3], al
        mov     byte [di+4], 0          ; kind 0 = request
        mov     [di+5], ah
        mov     word [di+6], 0          ; status
        mov     eax, [next_reqid]
        mov     [di+8], eax
        mov     [di+12], cx
        mov     word [di+14], 0         ; flags + reserved
        mov     ax, dx
        call    budget_start
        push    cx
        push    si
        lea     si, [tx_frame]
        mov     cx, 16
        call    tcp_send_all
        pop     si
        pop     cx
        jc      .transport_dead
        jcxz    .sent
        call    tcp_send_all            ; DS:SI body, CX = its length
        jc      .transport_dead
.sent:
        ; --- receive the reply header exactly ---
        push    ds
        pop     es
        mov     di, rx_hdr
        mov     cx, 16
        call    tcp_recv_exact
        jc      .transport_dead
        ; --- validate the header (contract section 3) ---
        cmp     word [rx_hdr], 'FD'
        jne     .framing_dead
        cmp     byte [rx_hdr+2], 1
        jne     .framing_dead
        mov     al, [rx_hdr+4]
        cmp     al, 1
        je      .kind_ok
        cmp     al, 2
        je      .kind_ok
        jmp     .framing_dead
.kind_ok:
        mov     al, [rx_hdr+3]
        cmp     al, [xact_op]
        jne     .framing_dead
        mov     al, [rx_hdr+5]
        cmp     al, [xact_map]
        jne     .framing_dead
        mov     eax, [rx_hdr+8]
        cmp     eax, [next_reqid]
        jne     .framing_dead
        cmp     word [rx_hdr+14], 0
        jne     .framing_dead
        mov     cx, [rx_hdr+12]
        cmp     cx, 512
        ja      .framing_dead
        cmp     byte [rx_hdr+4], 2
        je      .error_reply
        ; --- success: receive the body to the caller's target ---
        cmp     byte [xact_op], OP_DREAD
        jne     .check_write
        cmp     cx, [io_chunk]
        ja      .framing_dead
        jmp     .size_ok
.check_write:
        cmp     byte [xact_op], OP_DWRITE
        jne     .size_ok
        cmp     cx, 2
        jne     .framing_dead
.size_ok:
        test    cx, cx
        jz      .no_body
        push    cx
        cmp     word [rx_target_seg], 0
        je      .ds_seg
        mov     es, [rx_target_seg]
        jmp     .have_seg
.ds_seg:
        push    ds
        pop     es
.have_seg:
        mov     di, [rx_target_off]
        call    tcp_recv_exact
        pop     cx
        jc      .transport_dead
.no_body:
        cmp     byte [xact_op], OP_DWRITE
        jne     .accepted
        mov     ax, [rx_body]
        cmp     ax, [io_chunk]
        ja      .framing_dead
.accepted:
        inc     dword [next_reqid]
        clc
        jmp     .out
.error_reply:
        test    cx, cx
        jnz     .framing_dead          ; error replies have empty bodies
        mov     ax, [rx_hdr+6]
        mov     [xact_status], ax
        inc     dword [next_reqid]
        stc
        jmp     .out
.no_session:
        mov     ax, ERR_NOTREADY
        stc
        jmp     .out
.framing_dead:
        ; A framing error closes the connection (contract section 3)
        ; and fails the session: the byte stream can no longer be
        ; trusted, and no frame is ever replayed.
        call    sess_fail
        mov     ax, ERR_GENERAL
        stc
        jmp     .out
.transport_dead:
        call    sess_fail
        mov     ax, ERR_NOTREADY
        stc
.out:
        pop     es
        pop     di
        pop     si
        pop     dx
        pop     bx
        ret

; caps_negotiate: ask the server for bulk mode (bulk amendment,
; contract section 3). Runs once per fresh session, after DRIVE and
; before the first ATTACH. An error reply — the answer a classic
; server gives an opcode it does not know — or any other failure
; with the session still up means classic mode: nothing about the
; session changes, and the peer never sees a flagged frame. Only a
; success reply with the BULK bit sets sess_bulk.
caps_negotiate:
        push    ax
        push    cx
        push    dx
        push    si
        mov     byte [sess_bulk], 0
        mov     word [rx_target_off], rx_body
        mov     word [rx_target_seg], 0
        mov     al, OP_CAPS
        xor     ah, ah
        xor     cx, cx
        mov     dx, BUDGET_XACT
        call    xact
        jc      .done
        cmp     cx, 4
        jne     .done
        test    word [rx_body], 1
        jz      .done
        mov     byte [sess_bulk], 1
.done:
        pop     si
        pop     dx
        pop     cx
        pop     ax
        ret

; ---------------------------------------------------------------------------
; Bulk transfers (bulk amendment, contract section 3). A bulk request
; is one transaction under one request ID whose data crosses the wire
; as a sequence of ordinary <=512-byte frames; MORE (header byte 14,
; bit 0) marks every frame but the last. The tick budget and progress
; cap armed at the start cover the whole sequence, exactly as the
; section 2 limits treat any multi-transfer transaction.
; ---------------------------------------------------------------------------

; bulk_recv_hdr: receive one bulk reply header into rx_hdr and
; validate it against the request in flight (xact_op / xact_map /
; next_reqid), the shared shape of every reply check in xact.
; In:  AL = flags policy: 0 = the flags word must be zero (a final
;      reply), 1 = MORE may be set (a sequence frame)
; Out: CF clear: CX = body length, [bulk_more] = the MORE bit, and
;      the kind byte is at [rx_hdr+4] for the caller to dispatch on
;      CF set:   AX = ERR_GENERAL / ERR_NOTREADY and the session is
;      already failed — framing and transport deaths are
;      indistinguishable from xact's, so callers just propagate.
bulk_recv_hdr:
        push    bx
        push    dx
        push    si
        push    di
        push    es
        mov     [bulk_flagpol], al
        push    ds
        pop     es
        mov     di, rx_hdr
        mov     cx, 16
        call    tcp_recv_exact
        jc      .transport_dead
        cmp     word [rx_hdr], 'FD'
        jne     .framing_dead
        cmp     byte [rx_hdr+2], 1
        jne     .framing_dead
        mov     al, [rx_hdr+4]
        cmp     al, 1
        je      .kind_ok
        cmp     al, 2
        je      .kind_ok
        jmp     .framing_dead
.kind_ok:
        mov     al, [rx_hdr+3]
        cmp     al, [xact_op]
        jne     .framing_dead
        mov     al, [rx_hdr+5]
        cmp     al, [xact_map]
        jne     .framing_dead
        mov     eax, [rx_hdr+8]
        cmp     eax, [next_reqid]
        jne     .framing_dead
        ; Flags: byte 15 stays reserved, byte 14 may carry only MORE.
        cmp     byte [rx_hdr+15], 0
        jne     .framing_dead
        mov     al, [rx_hdr+14]
        test    al, 0FEh
        jnz     .framing_dead
        mov     [bulk_more], al
        cmp     byte [bulk_flagpol], 0
        jne     .len
        test    al, al
        jnz     .framing_dead
.len:
        mov     cx, [rx_hdr+12]
        cmp     cx, 512
        ja      .framing_dead
        clc
        jmp     .out
.framing_dead:
        call    sess_fail
        mov     ax, ERR_GENERAL
        stc
        jmp     .out
.transport_dead:
        call    sess_fail
        mov     ax, ERR_NOTREADY
        stc
.out:
        pop     es
        pop     di
        pop     si
        pop     dx
        pop     bx
        ret

; xact_bulk_read: one bulk DREAD.
; In:  AL = OP_DREAD, AH = wire mapping ID, request body in body_buf
;      (10 bytes), io_chunk = declared count (CHUNK < count <=
;      BULK_MAX), rx_target = canonical caller-buffer destination,
;      DX = budget in ticks.
; Out: CF clear: CX = total bytes delivered (<= io_chunk; a short
;                total is a genuine short read, i.e. EOF)
;      CF set:   AX = DOS error. A mid-sequence error reply returns
;                its status with the session alive and the partial
;                transfer discarded (the section 5 read rule);
;                transport and framing failures fail the session.
xact_bulk_read:
        push    bx
        push    dx
        push    si
        push    di
        push    es
        mov     [xact_op], al
        mov     [xact_map], ah
        cmp     byte [sess_state], 1
        jne     .no_session
        ; --- build the header; the 10-byte body streams from
        ; body_buf behind it ---
        mov     di, tx_frame
        mov     word [di], 'FD'
        mov     byte [di+2], 1
        mov     [di+3], al
        mov     byte [di+4], 0          ; kind 0 = request
        mov     [di+5], ah
        mov     word [di+6], 0          ; status
        mov     eax, [next_reqid]
        mov     [di+8], eax
        mov     word [di+12], 10
        mov     word [di+14], 0         ; flags + reserved
        mov     ax, dx
        call    budget_start
        lea     si, [tx_frame]
        mov     cx, 16
        call    tcp_send_all
        jc      .transport_dead
        mov     si, body_buf
        mov     cx, 10
        call    tcp_send_all
        jc      .transport_dead
        mov     dword [bulk_total], 0
.recv_frame:
        ; --- receive one frame of the sequence ---
        mov     al, 1                   ; sequence frame: MORE allowed
        call    bulk_recv_hdr
        jc      .out
        cmp     byte [rx_hdr+4], 2
        je      .error_reply
        ; A MORE frame that is not a full 512 bytes desynchronizes
        ; the sequence: the peer promised frames the declared count
        ; cannot account for.
        cmp     byte [bulk_more], 0
        je      .len_ok
        cmp     cx, 512
        jne     .framing_dead
.len_ok:
        ; The reply may be short (EOF) but never long: a frame that
        ; would carry the total past the declared count is an
        ; impossible reply count (contract section 3).
        movzx   eax, cx
        add     eax, [bulk_total]
        ; DIAGNOSTIC (register-preservation A/B): this comparison was
        ; `movzx edx, word [io_chunk]` + `cmp eax, edx`, which zeroed
        ; EDX bits 31-16 -- and the handler's outer frame restores
        ; only DX, so the clobber leaked to the DOS caller on every
        ; bulk read. The operands are bounded (io_chunk <= 32768,
        ; bulk_total + cx <= 33280), so the 16-bit compare in DX/AX
        ; is exact and EDX's upper half is never written. The three
        ; NOPs keep the region at its original 18 bytes: this build
        ; must stay size-identical to b838c27d so the hardware A/B
        ; isolates register preservation from code placement.
        mov     dx, [io_chunk]
        cmp     ax, dx
        nop
        nop
        nop
        ja      .framing_dead
        test    cx, cx
        jz      .frame_done
        ; Receive this frame's body straight into the caller's
        ; buffer at base + total, canonicalized per frame exactly
        ; as w_read canonicalizes per chunk: the offset stays in
        ; 0..15, so no FNSTACK call can carry out of the segment
        ; no matter how large the whole transfer is.
        push    cx
        ; DIAGNOSTIC (register-preservation A/B): the canonical
        ; destination sum was computed through EDX (`movzx edx, word
        ; [rx_target_off]` + `add eax, edx`), zeroing EDX bits 31-16
        ; the same way as the length check above. bulk_total <=
        ; 32768 and rx_target_off is canonical (0..15), so the sum
        ; fits 16 bits exactly and AX alone carries it; the shr and
        ; segment add below only ever consumed AX. Seven NOPs keep
        ; the region at its original 29 bytes (size-neutral
        ; diagnostic, see the length check above).
        mov     ax, word [bulk_total]
        add     ax, [rx_target_off]
        mov     di, ax
        and     di, 0Fh
        shr     ax, 4
        add     ax, [rx_target_seg]
        mov     es, ax
        nop
        nop
        nop
        nop
        nop
        nop
        nop
        call    tcp_recv_exact
        pop     cx
        jc      .transport_dead
.frame_done:
        movzx   eax, cx
        add     [bulk_total], eax
        cmp     byte [bulk_more], 0
        jne     .recv_frame
        inc     dword [next_reqid]
        mov     cx, [bulk_total]        ; low word: total <= 32768
        clc
        jmp     .out
.error_reply:
        test    cx, cx
        jnz     .framing_dead          ; error replies have empty bodies
        mov     ax, [rx_hdr+6]
        mov     [xact_status], ax
        inc     dword [next_reqid]
        stc
        jmp     .out
.no_session:
        mov     ax, ERR_NOTREADY
        stc
        jmp     .out
.framing_dead:
        call    sess_fail
        mov     ax, ERR_GENERAL
        stc
        jmp     .out
.transport_dead:
        call    sess_fail
        mov     ax, ERR_NOTREADY
        stc
.out:
        pop     es
        pop     di
        pop     si
        pop     dx
        pop     bx
        ret

; xact_bulk_write: one bulk DWRITE.
; In:  AL = OP_DWRITE, AH = wire mapping ID, request prefix in
;      body_buf (10 bytes), io_chunk = declared data count (CHUNK <
;      count <= BULK_MAX), bulk_src = canonical caller-buffer
;      source, DX = budget in ticks.
; Out: CF clear: the server's written count is at rx_body, as xact
;                leaves it
;      CF set:   AX = DOS error (same rules as xact_bulk_read)
xact_bulk_write:
        push    bx
        push    dx
        push    si
        push    di
        push    es
        mov     [xact_op], al
        mov     [xact_map], ah
        cmp     byte [sess_state], 1
        jne     .no_session
        mov     ax, dx
        call    budget_start
        mov     dword [bulk_total], 0
.frame:
        ; Remaining data and this frame's share of it. The first
        ; frame's body also carries the 10-byte request prefix, so
        ; it holds 502 data bytes; later frames hold a full 512.
        ; 32-bit math throughout: 32768 must never wrap a word.
        movzx   eax, word [io_chunk]
        sub     eax, [bulk_total]
        mov     ecx, 512
        cmp     dword [bulk_total], 0
        jne     .cap_ok
        mov     ecx, CHUNK
.cap_ok:
        cmp     eax, ecx
        jbe     .chunk_ok
        mov     eax, ecx
.chunk_ok:
        mov     [bulk_chunk], eax
        movzx   ecx, word [io_chunk]
        sub     ecx, [bulk_total]
        sub     ecx, eax
        mov     byte [bulk_more], 0
        test    ecx, ecx
        jz      .flags_ok
        mov     byte [bulk_more], FLAG_MORE
.flags_ok:
        ; --- header (flags byte carries MORE on all but the last) ---
        mov     di, tx_frame
        mov     word [di], 'FD'
        mov     byte [di+2], 1
        mov     al, [xact_op]
        mov     [di+3], al
        mov     byte [di+4], 0
        mov     al, [xact_map]
        mov     [di+5], al
        mov     word [di+6], 0
        mov     eax, [next_reqid]
        mov     [di+8], eax
        mov     eax, [bulk_chunk]
        cmp     dword [bulk_total], 0
        jne     .len_ok
        add     eax, 10
.len_ok:
        mov     [di+12], ax
        mov     al, [bulk_more]
        mov     [di+14], al
        mov     byte [di+15], 0
.send_hdr:
        lea     si, [tx_frame]
        mov     cx, 16
        call    tcp_send_all
        jc      .transport_dead
        cmp     dword [bulk_total], 0
        jne     .send_data
        mov     si, body_buf            ; the first frame's prefix
        mov     cx, 10                  ; streams behind its header
        call    tcp_send_all
        jc      .transport_dead
.send_data:
        ; --- this frame's data, straight from the caller's buffer ---
        mov     es, [bulk_src_seg]
        mov     si, [bulk_src_off]
        mov     cx, [bulk_chunk]        ; word load: chunk <= 512
        call    tcp_send_far
        jc      .transport_dead
        ; Advance the source pointer and the total by the chunk,
        ; canonicalizing the pointer per frame (bulk read's rule).
        mov     eax, [bulk_chunk]
        add     [bulk_total], eax
        movzx   edx, word [bulk_src_off]
        add     eax, edx
        mov     dx, ax
        and     dx, 0Fh
        mov     [bulk_src_off], dx
        shr     eax, 4
        add     [bulk_src_seg], ax
        cmp     byte [bulk_more], 0
        jne     .frame
        ; --- the server replies once, after the final frame ---
        xor     al, al                  ; a reply never carries MORE
        call    bulk_recv_hdr
        jc      .out
        cmp     byte [rx_hdr+4], 2
        je      .error_reply
        cmp     cx, 2
        jne     .framing_dead
        push    ds
        pop     es
        mov     di, rx_body
        call    tcp_recv_exact
        jc      .transport_dead
        mov     ax, [rx_body]
        cmp     ax, [io_chunk]
        ja      .framing_dead
        inc     dword [next_reqid]
        clc
        jmp     .out
.error_reply:
        test    cx, cx
        jnz     .framing_dead
        mov     ax, [rx_hdr+6]
        mov     [xact_status], ax
        inc     dword [next_reqid]
        stc
        jmp     .out
.no_session:
        mov     ax, ERR_NOTREADY
        stc
        jmp     .out
.framing_dead:
        call    sess_fail
        mov     ax, ERR_GENERAL
        stc
        jmp     .out
.transport_dead:
        call    sess_fail
        mov     ax, ERR_NOTREADY
        stc
.out:
        pop     es
        pop     di
        pop     si
        pop     dx
        pop     bx
        ret

; xact_io: the read/write workers' transaction entry. A negotiated
; bulk session with a count past the classic chunk goes to the bulk
; engines; everything else is the classic xact_handle exchange, byte
; for byte. BX = handle record, body in body_buf, per xact_handle.
xact_io:
        cmp     byte [sess_bulk], 0
        je      .classic
        cmp     word [io_chunk], CHUNK
        jbe     .classic
        cmp     al, OP_DREAD
        je      .bulk_read
        cmp     al, OP_DWRITE
        je      .bulk_write
.classic:
        jmp     xact_handle
.bulk_read:
        push    bx
        call    map_of_handle
        mov     ah, [bx+1]
        pop     bx
        mov     al, OP_DREAD
        mov     dx, BUDGET_XACT
        jmp     xact_bulk_read
.bulk_write:
        push    bx
        call    map_of_handle
        mov     ah, [bx+1]
        pop     bx
        mov     al, OP_DWRITE
        mov     dx, BUDGET_XACT
        jmp     xact_bulk_write

; health_check: lazy HEALTH on redirector entry (contract section
; 2). Runs only when the idle interval has elapsed; a failure fails
; the session and the calling operation with 15h.
; Out: CF clear = session healthy (or not yet due); CF set + AX=15h.
health_check:
        cmp     byte [sess_state], 1
        jne     .down
        push    ax
        push    dx
        call    now_ticks
        sub     ax, [last_health_lo]
        sbb     dx, [last_health_hi]
        ; DX:AX = elapsed ticks. Anything at or beyond a full day
        ; (0x1800B0) is certainly due; so is any high word at all,
        ; since the cadence is only 540 ticks.
        cmp     dx, 018h
        ja      .due
        jb      .chk
        cmp     ax, 0B0h
        jae     .due
.chk:
        test    dx, dx
        jnz     .due
        cmp     ax, HEALTH_IDLE
        jae     .due
        pop     dx
        pop     ax
        clc
        ret
.due:
        pop     dx
        pop     ax
        jmp     .run
.down:
        mov     ax, ERR_NOTREADY
        stc
        ret
.run:
        push    bx
        push    cx
        push    si
        mov     word [rx_target_off], rx_body
        mov     word [rx_target_seg], 0
        mov     al, OP_HEALTH
        xor     ah, ah
        xor     cx, cx
        mov     dx, BUDGET_XACT
        call    xact
        jc      .failed
        cmp     cx, 125
        jne     .bad
        cmp     word [rx_body], '20'
        jne     .bad
        cmp     byte [rx_body+2], '0'
        jne     .bad
        cmp     word [rx_body+3], ' H'
        jne     .bad
        cmp     byte [rx_body+5], '1'
        jne     .bad
        call    now_ticks
        mov     [last_health_lo], ax
        mov     [last_health_hi], dx
        clc
        jmp     .out
.bad:
        call    sess_fail
.failed:
        mov     ax, ERR_NOTREADY
        stc
.out:
        pop     si
        pop     cx
        pop     bx
        ret

; ---------------------------------------------------------------------------
; Redirector workers. DS = resident throughout; inputs and results
; travel through the saved-register frame (see FRGET/FRPUT).
; ---------------------------------------------------------------------------

body_buf        times 512 db 0  ; one request body under construction
rx_body         equ body_buf    ; ...and the reply body, once it is sent
path_buf        times 130 db 0  ; relative path from SDA_FNAME
path2_buf       times 130 db 0  ; relative path from SDA_FNAME2
; io_total is a dword on purpose: w_read/w_write compute the wire
; offset as SFT position + io_total with a 32-bit add, and a word
; declaration would pull io_chunk into the add's high half. All
; other accesses use its low word, which is the whole value (a
; single DOS transfer is at most 64 KB).
io_total        dd 0
io_chunk        dw 0
io_cap          dw 0            ; per-call count cap: CHUNK in classic
                                ; mode, BULK_MAX when bulk is negotiated
; Bulk sequence scratch. A bulk request moves up to 32 KB through
; 512-byte frames, so the only state it needs is a running total and
; the canonical DTA pointer — the amendment's whole point is that no
; buffer grows to hold the transfer.
bulk_total      dd 0
bulk_chunk      dd 0
bulk_more       db 0            ; MORE flag of the frame in hand
bulk_flagpol    db 0            ; reply flags policy for bulk_recv_hdr
bulk_src_seg    dw 0            ; canonical DTA source (bulk write)
bulk_src_off    dw 0
tcp_send_seg    dw 0            ; source segment for tcp_send_core

; Find state: 4 slots of 80 bytes. DOS keeps find state in the DTA,
; but the pattern path does not fit the 21 reserved bytes, so the
; DTA carries only the slot number (+1) and the slot lives here.
;   +0 cursor (dword)  +4 map slot  +5 state (0 free, 1 label
;   pending, 2 active)  +6 search attr  +7 pad  +8 pattern path (72)
FND_STRIDE      equ 8 + 130      ; same capacity as path_buf
fnd_table       times 4 * FND_STRIDE db 0

; sda_base -> ES:DI = the Swappable Data Area
sda_base:
        mov     es, [sda_seg]
        mov     di, [sda_off]
        ret

; get_dta -> ES:DI = current DTA (from SDA+0Ch)
get_dta:
        call    sda_base
        les     di, [es:di+SDA_DTA]
        ret

; fname_to_buf: ES:DI = source ASCIIZ (an SDA filename), DS:BX =
; destination buffer. Copies the relative part (after "X:\") and
; returns AL = drive index, CF set when the source is not in
; drive-letter form.
fname_to_buf:
        push    cx
        push    si
        push    di
        mov     si, di
        mov     al, [es:si]
        cmp     byte [es:si+1], ':'
        jne     .bad
        sub     al, 'A'
        jb      .bad
        cmp     al, 25
        ja      .bad
        push    ax
        mov     ch, 130
        add     si, 2
        cmp     byte [es:si], '\'
        jne     .copy
        inc     si
.copy:
        test    ch, ch
        jnz     .room
        pop     ax
        jmp     .bad
.room:
        dec     ch
        mov     cl, [es:si]
        mov     [bx], cl
        inc     si
        inc     bx
        test    cl, cl
        jnz     .copy
        pop     ax
        clc
        jmp     .out
.bad:
        stc
.out:
        pop     di
        pop     si
        pop     cx
        ret

; own_path: the SDA primary filename's letter must be one of ours.
; Out: BX = map record, AL = letter, DS:SI -> relative path in
; path_buf; CF set (and the caller chains) when not ours.
own_path:
        call    sda_base
        add     di, SDA_FNAME
        mov     bx, path_buf
        call    fname_to_buf
        jc      .no
        push    ax
        call    find_map
        pop     ax
        jc      .no
        mov     si, path_buf
        clc
        ret
.no:
        stc
        ret

; find_map: AL = letter -> BX = map record offset, CF clear when the
; letter is actively mapped.
find_map:
        push    cx
        push    dx
        mov     bx, map_table
        mov     cx, MAX_MAP
.loop:
        cmp     [bx], al
        je      .hit
        add     bx, MAP_STRIDE
        loop    .loop
        pop     dx
        pop     cx
        stc
        ret
.hit:
        pop     dx
        pop     cx
        clc
        ret

; lookup_handle: the frame's ES:DI is an SFT pointer.
; Out: BX = handle record, CF clear when it is one of ours.
lookup_handle:
        push    cx
        push    dx
        FRGET   ax, FR_ES
        mov     dx, ax
        FRGET   ax, FR_DI
        mov     bx, hnd_table
        mov     cx, MAX_HANDLES
.loop:
        cmp     word [bx], 0
        je      .next
        cmp     [bx], dx
        jne     .next
        cmp     [bx+2], ax
        je      .hit
.next:
        add     bx, HND_STRIDE
        loop    .loop
        pop     dx
        pop     cx
        stc
        ret
.hit:
        pop     dx
        pop     cx
        clc
        ret

; map_of_handle: BX = handle record -> BX = its map record.
map_of_handle:
        push    ax
        movzx   ax, byte [bx+8]
        push    bx
        mov     bx, MAP_STRIDE
        mul     bx
        pop     bx
        xchg    bx, ax
        add     bx, map_table
        pop     ax
        ret

; build_p: DS:SI = ASCIIZ -> append a counted string (u16 length +
; bytes) at DS:DI. DI advances past it.
build_p:
        push    ax
        push    cx
        push    si
        xor     cx, cx
.len:
        cmp     byte [si], 0
        je      .emit
        inc     si
        inc     cx
        jmp     .len
.emit:
        pop     si
        push    si
        mov     [di], cx
        add     di, 2
.body:
        mov     al, [si]
        test    al, al
        jz      .done
        mov     [di], al
        inc     si
        inc     di
        jmp     .body
.done:
        pop     si
        pop     cx
        pop     ax
        ret

; body_p_path: build a body holding one counted path from DS:SI.
; Returns CX = body length.
body_p_path:
        push    di
        mov     di, body_buf
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        ret

; xact_path: AL = opcode, BX = map record, DS:SI = relative path.
; Builds the one-path body and transacts. CF/AX per xact.
xact_path:
        push    bx
        push    cx
        push    dx
        push    si
        call    body_p_path
        mov     ah, [bx+1]
        mov     si, body_buf
        mov     dx, BUDGET_XACT
        call    xact
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; xact_simple: AL = opcode, BX = map record, body already in
; body_buf with CX = length. CF/AX per xact.
xact_simple:
        push    bx
        push    dx
        push    si
        mov     ah, [bx+1]
        mov     si, body_buf
        mov     dx, BUDGET_XACT
        call    xact
        pop     si
        pop     dx
        pop     bx
        ret

; xact_handle: xact_simple for the SFT verbs, whose BX is a handle
; record, not a map record. The frame's mapping byte lives on the
; map record, so resolve it first; the handle record is restored.
xact_handle:
        push    bx
        call    map_of_handle   ; BX = map record
        call    xact_simple
        pop     bx
        ret

; verb_done: common worker exit. CF set + AX = error, or CF clear.
verb_done:
        jc      .err
        call    frame_set_ok
        ret
.err:
        call    frame_set_error
        ret

; maybe_health: the lazy HEALTH gate before an owned file verb.
; CF set + AX = 15h when the session is down or the check failed.
maybe_health:
        cmp     byte [sess_state], 1
        jne     .dead
        call    health_check
        ret
.dead:
        mov     ax, ERR_NOTREADY
        stc
        ret

; ---------------------------------------------------------------------------
; Dispatch. Unowned functions chain to the previous handler.
; ---------------------------------------------------------------------------

redir_dispatch:
        FRGET   ax, FR_AX
        ; --- SFT-owned functions first (handle table decides) ---
        cmp     al, 06h
        je      .sft
        cmp     al, 07h
        je      .sft
        cmp     al, 08h
        je      .sft
        cmp     al, 09h
        je      .sft
        cmp     al, 0Ah
        je      .sft
        cmp     al, 21h
        je      .sft
        ; --- CDS-owned functions ---
        cmp     al, 0Ch
        je      .cds
        cmp     al, 0A3h
        je      .cds
        ; --- broadcast functions: serve ours, then chain ---
        cmp     al, 1Dh
        je      .bcast_close
        cmp     al, 20h
        je      .bcast_flush
        cmp     al, 22h
        je      .bcast_close
        ; --- find next: ownership lives in the DTA ---
        cmp     al, 1Ch
        je      .findnext
        ; --- everything else is path-owned ---
        cmp     al, 01h
        je      .path
        cmp     al, 03h
        je      .path
        cmp     al, 05h
        je      .path
        cmp     al, 0Eh
        je      .path
        cmp     al, 0Fh
        je      .path
        cmp     al, 11h
        je      .path
        cmp     al, 13h
        je      .path
        cmp     al, 16h
        je      .path
        cmp     al, 17h
        je      .path
        cmp     al, 1Bh
        je      .path
        cmp     al, 23h
        je      .path
        cmp     al, 2Eh
        je      .path
        jmp     chain_onward
.sft:
        call    lookup_handle
        jnc     .known_sft
        call    sft_ptr
        mov     ax, [es:di+SFT_FLAGS]
        test    ax, 8000h
        jz      chain_onward_jmp
        and     al, 1Fh
        call    find_map
        jc      chain_onward_jmp
        mov     ax, ERR_NOTREADY
        cmp     byte [sess_state], 1
        jne     .sft_dead
        mov     ax, ERR_STALE
        jmp     .sft_dead
.known_sft:
        call    maybe_health
        jc      .sft_dead
        FRGET   ax, FR_AX
        cmp     al, 06h
        je      w_close
        cmp     al, 07h
        je      w_flush
        cmp     al, 08h
        je      w_read
        cmp     al, 09h
        je      w_write
        cmp     al, 0Ah
        je      w_lock
        jmp     w_seek          ; 21h
.sft_dead:
        call    frame_set_error
        ret
.cds:
        FRGET   ax, FR_ES
        mov     es, ax
        FRGET   di, FR_DI
        mov     al, [es:di]     ; first path byte = letter character
        sub     al, 'A'
        call    find_map
        jc      chain_onward_jmp
        call    maybe_health
        jc      .sft_dead
        FRGET   ax, FR_AX
        cmp     al, 0Ch
        je      w_dfree
        jmp     w_dfree_x
.bcast_close:
        mov     dl, 0
        call    close_all
        jmp     chain_onward
.bcast_flush:
        mov     dl, 1
        call    close_all
        jmp     chain_onward
.findnext:
        call    w_findnext_pre
        jc      chain_onward_jmp
        call    maybe_health
        jc      .sft_dead
        jmp     w_findnext
.path:
        call    own_path
        jc      chain_onward_jmp
        call    maybe_health
        jc      .sft_dead
        FRGET   ax, FR_AX
        cmp     al, 01h
        je      w_rmdir
        cmp     al, 03h
        je      w_mkdir
        cmp     al, 05h
        je      w_chdir
        cmp     al, 0Eh
        je      w_setattr
        cmp     al, 0Fh
        je      w_getattr
        cmp     al, 11h
        je      w_rename
        cmp     al, 13h
        je      w_delete
        cmp     al, 16h
        je      w_open
        cmp     al, 17h
        je      w_create
        cmp     al, 1Bh
        je      w_findfirst
        cmp     al, 23h
        je      w_canon
        jmp     w_xopen         ; 2Eh
chain_onward_jmp:
        jmp     chain_onward

; close_all: DL = DCLOSE mode (0 close, 1 flush). Serves every local
; handle; errors are swallowed because the broadcast must go on to
; the next redirector in the chain regardless.
close_all:
        push    bx
        push    cx
        push    dx
        push    si
        cmp     byte [sess_state], 1
        jne     .none
        mov     bx, hnd_table
        mov     cx, MAX_HANDLES
.loop:
        cmp     word [bx], 0
        je      .next
        push    bx
        push    cx
        mov     di, body_buf
        mov     eax, [bx+4]
        mov     [di], eax
        mov     [di+4], dl
        push    bx
        call    map_of_handle
        mov     ah, [bx+1]
        pop     bx
        mov     al, OP_DCLOSE
        mov     si, body_buf
        mov     cx, 5
        push    dx
        mov     dx, BUDGET_CLEAN
        call    xact
        pop     dx
        pop     cx
        pop     bx
        test    dl, dl
        jnz     .next
        mov     word [bx], 0    ; close retires the local entry
.next:
        add     bx, HND_STRIDE
        loop    .loop
.none:
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; ---------------------------------------------------------------------------
; Directory and path verbs
; ---------------------------------------------------------------------------

w_rmdir:
        mov     al, OP_DRMDIR
        call    xact_path
        jmp     verb_done

w_mkdir:
        mov     al, OP_DMKDIR
        call    xact_path
        jmp     verb_done

w_delete:
        mov     al, OP_DDEL
        call    xact_path
        jmp     verb_done

; CHDIR: verify the target exists as a directory on the server
; (DSTAT), then publish it in the CDS and the letter's shadow —
; the kernel reads the current directory back out of the CDS.
w_chdir:
        push    bx
        mov     al, OP_DSTAT
        call    xact_path
        jc      .err
        test    byte [rx_body], 10h     ; M.attr directory bit
        jz      .notdir
        pop     bx
        push    bx
        push    si
        push    di
        push    es
        ; Stage the absolute name in path2_buf first: the SDA and
        ; the CDS live in different segments and both reads and
        ; writes are easier from a resident scratch copy.
        call    sda_base
        mov     si, di
        add     si, SDA_FNAME
        mov     di, path2_buf
        mov     cx, 67          ; CDS includes drive, colon and terminator
.stage:
        mov     al, [es:si]
        mov     [di], al
        inc     si
        inc     di
        test    al, al
        jz      .fits
        loop    .stage
        pop     es
        pop     di
        pop     si
        jmp     .notdir
.fits:
        ; CDS path := staged absolute name
        les     di, [bx+92]
        mov     si, path2_buf
.publish:
        mov     al, [si]
        mov     [es:di], al
        inc     si
        inc     di
        test    al, al
        jnz     .publish
        ; shadow current directory = relative path (path_buf)
        lea     di, [bx+26]
        mov     si, path_buf
.shadow:
        mov     al, [si]
        mov     [di], al
        inc     si
        inc     di
        test    al, al
        jnz     .shadow
        pop     es
        pop     di
        pop     si
        pop     bx
        call    frame_set_ok
        ret
.notdir:
        pop     bx
        mov     ax, ERR_PATH
        call    frame_set_error
        ret
.err:
        pop     bx
        call    frame_set_error
        ret

; GETATTR (110Fh): attributes return in AX; no SFT is supplied.
w_getattr:
        push    di
        mov     di, body_buf
        mov     byte [di], 0            ; DATTR mode 0 = get
        mov     byte [di+1], 0
        add     di, 2
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        mov     al, OP_DATTR
        call    xact_simple
        jc      verb_done.err
        movzx   ax, byte [rx_body]
        FRPUT   FR_AX, ax
        call    frame_set_ok
        ret

; SETATTR (110Eh): the new attributes arrive in CX.
w_setattr:
        FRGET   cx, FR_CX
        push    di
        mov     di, body_buf
        mov     byte [di], 1            ; DATTR mode 1 = set
        mov     [di+1], cl
        add     di, 2
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        mov     al, OP_DATTR
        call    xact_simple
        jmp     verb_done

; RENAME (1111h): both names are ours or DOS hears 11h (different
; device). The target is at SDA_FNAME2 (guest verification pending).
w_rename:
        push    bx
        push    si
        push    di
        push    es
        call    sda_base
        add     di, SDA_FNAME2
        mov     bx, path2_buf
        call    fname_to_buf
        jc      .bad
        mov     ah, al                  ; target letter
        call    own_path                ; reload BX = map, AL = letter
        jc      .bad
        cmp     al, ah
        jne     .notsame
        mov     di, body_buf
        mov     si, path_buf
        call    build_p
        mov     si, path2_buf
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     es
        pop     di
        pop     si
        pop     bx
        mov     al, OP_DREN
        call    xact_simple
        jmp     verb_done
.notsame:
        pop     es
        pop     di
        pop     si
        pop     bx
        mov     ax, ERR_NOTSAME
        call    frame_set_error
        ret
.bad:
        pop     es
        pop     di
        pop     si
        pop     bx
        jmp     chain_onward

; CANONICALIZE (1123h): decline with carry — the booted 2046 probe
; proved DOS then canonicalizes the path locally.
w_canon:
        FRGET   ax, FR_AX
        call    frame_set_error
        ret

; ---------------------------------------------------------------------------
; SFT verbs. On entry BX = handle record (from lookup_handle).
; ---------------------------------------------------------------------------

; sft_ptr -> ES:DI = the caller's SFT (from the frame)
sft_ptr:
        FRGET   ax, FR_ES
        mov     es, ax
        FRGET   di, FR_DI
        ret

w_close:
        push    bx
        mov     di, body_buf
        mov     eax, [bx+4]
        mov     [di], eax
        mov     byte [di+4], 0          ; DCLOSE mode 0 = close
        mov     cx, 5
        mov     al, OP_DCLOSE
        call    xact_handle
        pop     bx
        ; Retire the local entry and drop the SFT reference count
        ; (the build 2046 fixture's close does exactly this), even
        ; when the wire close failed: the session is gone either way
        ; and an application must never hang on close.
        mov     word [bx], 0
        call    sft_ptr
        dec     word [es:di+SFT_COUNT]
        call    frame_set_ok
        ret

w_flush:
        push    bx
        mov     di, body_buf
        mov     eax, [bx+4]
        mov     [di], eax
        mov     byte [di+4], 1          ; DCLOSE mode 1 = flush
        mov     cx, 5
        mov     al, OP_DCLOSE
        call    xact_handle
        pop     bx
        jmp     verb_done

w_lock:
        ; Advisory only (SPEC 6.1): succeed locally, touch nothing.
        xor     ax, ax
        FRPUT   FR_AX, ax
        call    frame_set_ok
        ret

; READ (1108h): CX = count in, count actually read out. Data lands
; directly in the caller's DTA, in <=502-byte requests in classic
; mode or one bulk request of up to 32768 bytes when negotiated,
; advancing the SFT position by the confirmed total only.
w_read:
        push    bx
        call    get_dta                 ; ES:DI = DTA
        mov     [io_dta_seg], es
        mov     [io_dta_off], di
        mov     word [io_total], 0
        FRGET   cx, FR_CX
        mov     [io_want], cx
        mov     word [io_cap], CHUNK
        cmp     byte [sess_bulk], 0
        je      .cap_set
        mov     word [io_cap], BULK_MAX
.cap_set:
.loop:
        mov     ax, [io_want]
        sub     ax, [io_total]
        jz      .finish
        cmp     ax, [io_cap]
        jbe     .chunk_set
        mov     ax, [io_cap]
.chunk_set:
        mov     [io_chunk], ax
        ; body: handle, offset = SFT position + total, count
        pop     bx
        push    bx
        mov     di, body_buf
        mov     eax, [bx+4]
        mov     [di], eax
        call    sft_ptr
        mov     eax, [es:di+SFT_POS]
        add     eax, [io_total]
        mov     di, body_buf    ; sft_ptr returned the SFT in ES:DI;
        ; the body stores must land back in body_buf
        mov     [di+4], eax
        mov     ax, [io_chunk]
        mov     [di+8], ax
        mov     cx, 10
        ; reply body goes straight to DTA + total, the pointer in
        ; canonical form: segment advanced by the offset's whole
        ; paragraphs, offset left in 0..15. FNSTACK rejects any
        ; buffer whose offset + length carries out of 16 bits —
        ; tcp.S validates with addw and a carry check, so even a
        ; buffer ending exactly at 0x10000 is refused — and a
        ; canonical pointer keeps every call hundreds of bytes
        ; away from that line, for chunks of any size.
        movzx   eax, word [io_dta_off]
        add     eax, [io_total]
        mov     dx, ax
        and     dx, 0Fh
        mov     [rx_target_off], dx
        shr     eax, 4
        add     ax, [io_dta_seg]
        mov     [rx_target_seg], ax
        mov     al, OP_DREAD
        call    xact_io
        mov     word [rx_target_off], rx_body
        mov     word [rx_target_seg], 0
        jc      .xerr
        ; CX = bytes received this chunk
        add     [io_total], cx
        cmp     cx, [io_chunk]
        jb      .finish                 ; short read = EOF
        jmp     .loop
.xerr:
        ; Amended rule (contract amendment, owner's ruling
        ; 2026-12-17): a failed chunk ends the read with the
        ; error, even when earlier chunks landed. The original
        ; confirmed-prefix rule returned the prefix as a short
        ; count, which DOS callers cannot tell from end-of-file —
        ; XCOPY filed a truncated WAD as a complete copy on
        ; hardware because of it. After a transport failure the
        ; session is dead and the handle invalid, so the prefix
        ; could never be followed up anyway; a short count on a
        ; read now means only a genuine short reply (real EOF).
        pop     bx
        call    frame_set_error
        ret
.finish:
        call    sft_ptr
        ; The position is a dword: a 16-bit add drops the carry out
        ; of the low word and wraps the position at every 64 KiB
        ; boundary (the hardware qualification DOOM GPF, 2026-12-17:
        ; everything past the first wrap was replayed data).
        mov     eax, [io_total]
        add     [es:di+SFT_POS], eax
        FRPUT   FR_CX, ax
        pop     bx
        call    frame_set_ok
        ret

; WRITE (1109h): mirror of read. A confirmed prefix is returned as a
; short count; only a zero-progress failure is an error.
w_write:
        push    bx
        call    get_dta
        mov     [io_dta_seg], es
        mov     [io_dta_off], di
        mov     word [io_total], 0
        FRGET   cx, FR_CX
        mov     [io_want], cx
        mov     word [io_cap], CHUNK
        cmp     byte [sess_bulk], 0
        je      .cap_set
        mov     word [io_cap], BULK_MAX
.cap_set:
        test    cx, cx
        jz      .zero
.loop:
        mov     ax, [io_want]
        sub     ax, [io_total]
        jz      .finish
        cmp     ax, [io_cap]
        jbe     .chunk_set
        mov     ax, [io_cap]
.chunk_set:
        mov     [io_chunk], ax
.send:
        pop     bx
        push    bx
        ; body: handle, offset, count, then the data from the DTA
        mov     di, body_buf
        mov     eax, [bx+4]
        mov     [di], eax
        call    sft_ptr
        mov     eax, [es:di+SFT_POS]
        add     eax, [io_total]
        mov     di, body_buf    ; (sft_ptr clobbered DI, as in w_read)
        mov     [di+4], eax
        mov     ax, [io_chunk]
        mov     [di+8], ax
        ; In bulk mode the data never enters body_buf: up to 32 KB
        ; cannot fit a 512-byte buffer, and growing that buffer is
        ; exactly what the amendment forbids. The bulk engine
        ; streams the frames straight from the DTA, so here only
        ; the canonical source pointer is computed.
        cmp     byte [sess_bulk], 0
        je      .copy_prep
        cmp     word [io_chunk], CHUNK
        jbe     .copy_prep
        movzx   eax, word [io_dta_off]
        add     eax, [io_total]
        mov     dx, ax
        and     dx, 0Fh
        mov     [bulk_src_off], dx
        shr     eax, 4
        add     ax, [io_dta_seg]
        mov     [bulk_src_seg], ax
        mov     al, OP_DWRITE
        call    xact_io
        jc      .xerr
        jmp     .replied
.copy_prep:
        push    bx
        push    cx
        push    si
        push    di
        movzx   eax, word [io_dta_off]
        add     eax, [io_total]
        mov     si, ax
        and     si, 0Fh
        shr     eax, 4
        add     ax, [io_dta_seg]
        mov     es, ax                  ; ES:SI = source in DTA,
                                        ; canonical as in w_read
        mov     di, body_buf+10
        mov     cx, [io_chunk]
        test    cx, cx
        jz      .copied         ; loop with CX=0 would wrap to 64K and
.copy:                          ; smear the resident image (the zero
        mov     al, [es:si]     ; write's first guest run hung here)
        mov     [di], al
        inc     si
        inc     di
        loop    .copy
.copied:
        pop     di
        pop     si
        pop     cx
        pop     bx
        mov     cx, [io_chunk]
        add     cx, 10
        mov     al, OP_DWRITE
        call    xact_io
        jc      .xerr
.replied:
        ; reply: written (u16) at rx_body
        mov     ax, [rx_body]
        add     [io_total], ax
        cmp     ax, [io_chunk]
        jb      .finish                 ; short write: report prefix
        jmp     .loop
.zero:
        ; A zero-count write is DOS's truncate/extend at the current
        ; position, not a no-op: the contract gives DWRITE count 0
        ; exactly that meaning, so it must reach the server. FreeCOM
        ; COPY pre-sizes its target this way; skipping the frame made
        ; every COPY to a network drive fail as "disc full".
        mov     word [io_chunk], 0
        jmp     .send
.xerr:
        cmp     word [io_total], 0
        jne     .finish
        pop     bx
        call    frame_set_error
        ret
.finish:
        call    sft_ptr
        mov     eax, [io_total]         ; dword add, as in w_read:
        add     [es:di+SFT_POS], eax    ; a word add wraps at 64 KiB
        cmp     word [io_want], 0
        jne     .grow
        ; A zero-count write is DOS's set-length: the size becomes
        ; the position whether the file shrank or grew. The
        ; grow-only update below would leave the old, larger size
        ; in the SFT after a truncation, and DOS trusts that size
        ; (a seek from end would land past the real EOF).
        mov     eax, [es:di+SFT_POS]
        mov     [es:di+SFT_SIZE], eax
        jmp     .size_ok
.grow:
        ; size grows to the new position when the write passed it
        mov     eax, [es:di+SFT_POS]
        cmp     eax, [es:di+SFT_SIZE]
        jbe     .size_ok
        mov     [es:di+SFT_SIZE], eax
.size_ok:
        mov     ax, [io_total]          ; count, not the new position:
        FRPUT   FR_CX, ax               ; EAX above holds the position
        pop     bx
        call    frame_set_ok
        ret

io_dta_ptr:
io_dta_off      dw 0
io_dta_seg      dw 0
io_want         dw 0

; SEEK (1121h): signed displacement from end in CX:DX (CX high),
; new absolute position returns in DX:AX and lands in the SFT.
w_seek:
        push    bx
        mov     di, body_buf
        mov     eax, [bx+4]
        mov     [di], eax
        FRGET   ax, FR_DX
        mov     [di+4], ax              ; displacement low word
        FRGET   ax, FR_CX
        mov     [di+6], ax              ; displacement high word
        mov     cx, 8
        mov     al, OP_DSEEK
        call    xact_handle
        pop     bx
        jc      verb_done.err
        mov     eax, [rx_body]          ; absolute position
        push    eax                     ; sft_ptr loads AX with the
        call    sft_ptr                 ; SFT segment on its way in,
        pop     eax                     ; which would destroy this
        mov     [es:di+SFT_POS], eax
        FRPUT   FR_AX, ax               ; low word in AX
        shr     eax, 16
        FRPUT   FR_DX, ax               ; high word in DX
        call    frame_set_ok
        ret

; ---------------------------------------------------------------------------
; Open / create. BX = map record on entry (from own_path).
; ---------------------------------------------------------------------------

; fill_sft: DS:SI -> M (attr, time, date, size), ES:DI = SFT,
; AL = letter. Fills the fields the kernel expects a redirector to
; own and leaves the mode word (the kernel's access mode) alone.
fill_sft:
        ; The flags word goes first: AL carries the letter on entry
        ; and the M loads below overwrite AX, so storing flags last
        ; would publish the date's low byte as the drive index.
        mov     ah, 80h
        mov     [es:di+SFT_FLAGS], ax   ; network | drive index
        mov     cl, [si]
        mov     [es:di+SFT_ATTR], cl
        mov     ax, [si+1]
        mov     [es:di+SFT_TIME], ax
        mov     ax, [si+3]
        mov     [es:di+SFT_DATE], ax
        mov     eax, [si+5]
        mov     [es:di+SFT_SIZE], eax
        mov     dword [es:di+SFT_POS], 0
        ret

; open_common: shared tail of DOPEN/DCREATE.
; In: BX = map record, reply in rx_body: handle(4), M(9) [, taken]
;     AL = access used. Out: worker exit (frame set).
open_common:
        push    bx
        call    sft_ptr                 ; ES:DI = SFT
        ; find a free handle slot first
        mov     si, hnd_table
        mov     cx, MAX_HANDLES
.find:
        cmp     word [si], 0
        je      .slot
        add     si, HND_STRIDE
        loop    .find
        ; table full: close the server handle we just made, then 04h
        mov     di, body_buf
        mov     eax, [rx_body]
        mov     [di], eax
        mov     byte [di+4], 0
        push    bx
        mov     al, OP_DCLOSE
        mov     cx, 5
        call    xact_simple
        pop     bx
        pop     bx
        mov     ax, ERR_TOOMANY
        call    frame_set_error
        ret
.slot:
        mov     [si], es
        mov     [si+2], di
        mov     eax, [rx_body]
        mov     [si+4], eax             ; server handle
        ; slot index of the map record
        mov     ax, bx
        sub     ax, map_table
        push    cx
        xor     dx, dx
        mov     cx, MAP_STRIDE
        div     cx
        pop     cx
        mov     [si+8], al
        ; access: recover from the SFT mode word
        mov     al, [es:di+SFT_MODE]
        and     al, 3
        mov     [si+9], al
        ; fill the SFT from M at rx_body+4
        push    si
        lea     si, [rx_body+4]
        ; letter for the flags word: from the map record
        mov     al, [bx]
        call    fill_sft
        pop     si
        pop     bx
        call    frame_set_ok
        ret

w_open:
        push    bx
        call    sft_ptr
        mov     al, [es:di+SFT_MODE]
        and     al, 3
        push    di
        mov     di, body_buf
        mov     [di], al
        inc     di
        mov     si, path_buf
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        pop     bx
        push    bx
        mov     al, OP_DOPEN
        call    xact_simple
        pop     bx
        jc      verb_done.err
        jmp     open_common

w_create:
        push    bx
        FRGET   cx, FR_CX               ; attributes for the new file
        call    sft_ptr
        mov     al, [es:di+SFT_MODE]
        and     al, 3
        push    di
        mov     di, body_buf
        mov     [di], al                ; access
        mov     byte [di+1], 12h        ; truncate + create (DOS 3Ch)
        mov     [di+2], cl              ; attributes
        add     di, 3
        mov     si, path_buf
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        pop     bx
        push    bx
        mov     al, OP_DCREATE
        call    xact_simple
        pop     bx
        jc      verb_done.err
        jmp     open_common

; EXTENDED OPEN (112Eh): action/attribute/mode words live in the
; SDA; the taken action returns in CX.
w_xopen:
        push    bx
        push    di
        call    sda_base
        mov     ax, [es:di+SDA_XACTION]
        mov     [xo_action], al
        mov     ax, [es:di+SDA_XATTR]
        mov     [xo_attr], al
        mov     ax, [es:di+SDA_XMODE]
        mov     [xo_mode], al
        mov     di, body_buf
        mov     al, [xo_mode]
        and     al, 3
        mov     [di], al
        mov     al, [xo_action]
        mov     [di+1], al
        mov     al, [xo_attr]
        mov     [di+2], al
        add     di, 3
        mov     si, path_buf
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        pop     bx
        push    bx
        mov     al, OP_DCREATE
        call    xact_simple
        pop     bx
        jc      verb_done.err
        movzx   ax, byte [rx_body+13]   ; taken: 1 opened 2 created 3 replaced
        FRPUT   FR_CX, ax
        jmp     open_common

xo_action       db 0
xo_attr         db 0
xo_mode         db 0

; ---------------------------------------------------------------------------
; Disk free space. BX = map record on entry.
; ---------------------------------------------------------------------------

w_dfree:
        mov     al, OP_DFREE
        xor     cx, cx
        call    xact_simple
        jc      verb_done.err
        mov     ax, [rx_body]           ; sectors per cluster
        xor     ah, ah                  ; media byte stays zero (2046)
        FRPUT   FR_AX, ax
        mov     ax, [rx_body+6]         ; total clusters
        FRPUT   FR_BX, ax
        mov     ax, [rx_body+4]         ; bytes per sector
        FRPUT   FR_CX, ax
        mov     ax, [rx_body+2]         ; free clusters
        FRPUT   FR_DX, ax
        call    frame_set_ok
        ret

w_dfree_x:
        mov     al, OP_DFREE
        xor     cx, cx
        call    xact_simple
        jc      verb_done.err
        ; total sectors = spc * total clusters -> AX:BX (hi:lo)
        mov     ax, [rx_body]
        mul     word [rx_body+6]
        FRPUT   FR_AX, dx
        FRPUT   FR_BX, ax
        ; free sectors = spc * free clusters -> CX:DX (hi:lo)
        mov     ax, [rx_body]
        mul     word [rx_body+2]
        FRPUT   FR_CX, dx
        FRPUT   FR_DX, ax
        mov     ax, [rx_body+4]
        FRPUT   FR_SI, ax
        call    frame_set_ok
        ret

; ---------------------------------------------------------------------------
; Find first / next (111Bh / 111Ch)
; ---------------------------------------------------------------------------

ff_dirlen       dw 0
fn_slot         dw 0            ; find slot record, or 0FFFFh = dead
fn_map          dw 0            ; map record for the active find

; fnd_alloc -> BX = slot record (evicting slot 0 when all are busy:
; an evicted search hears 12h on its next call, per the contract)
fnd_alloc:
        push    cx
        mov     bx, fnd_table
        mov     cx, 4
.find:
        cmp     byte [bx+5], 0
        je      .got
        add     bx, FND_STRIDE
        loop    .find
        mov     bx, fnd_table
.got:
        pop     cx
        ret

; fill_dta_entry: DS:SI -> M, DS:DX -> name, CX = name length.
; The build 2046 kernel does not read a user-DTA layout back from
; the redirector. DosFindFirst/Next point the SDA DTA field at the
; kernel's own sda_tmp_dm, copy only its first 21 bytes to the user
; DTA, and take attr/time/date/size/name from the dirent that sits
; immediately after it (dosfns.c pop_dmp). In build 2046 that
; dirent starts at DTA+21: 11-byte FCB name (space-padded, no dot)
; at +21, attr at +32, time at +43, date at +45, size at +49. The
; offsets were read off a pattern-fill diagnostic in the QEMU guest
; (2026-12-17): DIR displayed the pattern bytes at exactly those
; positions. The 21-byte search record before it is stamped
; separately by dta_mark. Writing the MS-DOS user-DTA layout (attr
; at +21, ASCIIZ name at +30) instead looks fine to a fixture that
; reads that layout back, and garbage to the real kernel.
fill_dta_entry:
        push    bx
        push    cx
        push    si
        push    di
        push    es
        mov     bx, si          ; BX = M
        call    get_dta         ; ES:DI = DTA (the kernel's sda_tmp_dm)
        mov     al, [bx]
        mov     [es:di+21+11], al       ; dir_attrib
        mov     ax, [bx+1]
        mov     [es:di+21+22], ax       ; dir_time
        mov     ax, [bx+3]
        mov     [es:di+21+24], ax       ; dir_date
        mov     eax, [bx+5]
        mov     [es:di+21+28], eax      ; dir_size
        add     di, 21                  ; DI -> dir_name
        mov     si, dx                  ; SI -> dotted name
        push    dx
        mov     dx, cx                  ; DX = name bytes remaining
        xor     cx, cx                  ; CX = field position 0..10
        ; The name is a counted string, not NUL-terminated: the reply
        ; buffer is reused, so bytes past the count are the previous
        ; entry's tail (a guest DIR showed SUBDIR with a stale TXT
        ; extension before this bound existed). DX == 0 ends the name
        ; exactly like a NUL does.
.stem:
        cmp     cx, 8
        jae     .ext
        test    dx, dx
        jz      .padstem
        mov     al, [si]
        test    al, al
        jz      .padstem
        cmp     al, '.'
        je      .dot
        mov     [es:di], al
        inc     si
        dec     dx
        inc     di
        inc     cx
        jmp     .stem
.dot:
        inc     si                      ; skip the dot
        dec     dx
.padstem:
        cmp     cx, 8
        jae     .ext
        mov     byte [es:di], ' '
        inc     di
        inc     cx
        jmp     .padstem
.ext:
        test    dx, dx
        jz      .padext
        cmp     byte [si], '.'          ; an 8-char stem leaves the
        jne     .extchar                ; dot unconsumed: skip it
        inc     si
        dec     dx
.extchar:
        cmp     cx, 11
        jae     .done
        test    dx, dx
        jz      .padext
        mov     al, [si]
        test    al, al
        jz      .padext
        mov     [es:di], al
        inc     si
        dec     dx
        inc     di
        inc     cx
        jmp     .ext
.padext:
        cmp     cx, 11
        jae     .done
        mov     byte [es:di], ' '
        inc     di
        inc     cx
        jmp     .padext
.done:
        pop     dx
        pop     es
        pop     di
        pop     si
        pop     cx
        pop     bx
        ret

; dta_mark: AL = letter, BX = find slot record. Stamps the DTA
; reserved area so find next can find its way back.
dta_mark:
        push    bx
        push    di
        push    es
        push    ax
        call    get_dta
        pop     ax
        or      al, 80h
        mov     [es:di], al
        mov     ax, bx
        sub     ax, fnd_table
        push    cx
        xor     dx, dx
        mov     cx, FND_STRIDE
        div     cx
        pop     cx
        inc     al
        mov     [es:di+1], al
        pop     es
        pop     di
        pop     bx
        ret

; map_slot_index: BX = map record -> AL = slot index.
map_slot_index:
        push    bx
        push    cx
        push    dx
        mov     ax, bx
        sub     ax, map_table
        xor     dx, dx
        mov     cx, MAP_STRIDE
        div     cx
        pop     dx
        pop     cx
        pop     bx
        ret

; fnd_setup: BX = find slot, SI = map record. Records the owning
; map slot, the search attr and the full pattern path in the slot.
fnd_setup:
        push    ax
        push    bx
        push    si
        push    di
        xchg    bx, si                  ; BX = map, SI = slot
        call    map_slot_index
        mov     bx, si
        mov     [bx+4], al
        mov     al, [ff_attr]
        mov     [bx+6], al
        lea     di, [bx+8]
        mov     si, path_buf
.copy:
        mov     al, [si]
        mov     [di], al
        inc     si
        inc     di
        test    al, al
        jnz     .copy
        pop     di
        pop     si
        pop     bx
        pop     ax
        ret

w_findfirst:
        push    bx                      ; map record, kept throughout
        ; split the pattern path at its last backslash
        mov     si, path_buf
        xor     cx, cx                  ; CX = index after last slash
        xor     dx, dx                  ; DX = scan index
.scan:
        mov     al, [si]
        test    al, al
        jz      .split_done
        inc     si
        inc     dx
        cmp     al, '\'
        jne     .scan
        mov     cx, dx
        jmp     .scan
.split_done:
        mov     [ff_dirlen], cx
        ; search attribute from the SDA (guest verification pending)
        call    sda_base
        mov     al, [es:di+SDA_FINDATTR]
        mov     [ff_attr], al
        call    fnd_alloc
        mov     [fn_slot], bx           ; BX = slot throughout
        push    bp
        mov     bp, sp
        mov     si, [ss:bp+2]           ; map record (pushed at entry)
        pop     bp
        call    fnd_setup               ; BX = slot, SI = map record
        ; volume label at the root is served locally from ATTACH
        mov     al, [ff_attr]
        test    al, 08h
        jz      .remote
        cmp     word [ff_dirlen], 0
        jne     .remote
        mov     byte [bx+5], 1          ; label pending
        call    dta_mark_by_slot
        ; DTA entry: the label itself (name in the map record)
        pop     bx                      ; map record
        lea     dx, [bx+17]
        push    dx
        xor     cx, cx
        mov     si, dx
.label_len:
        cmp     byte [si], 0
        je      .label_go
        inc     si
        inc     cx
        jmp     .label_len
.label_go:
        pop     dx
        mov     si, ff_fake_m
        mov     byte [ff_fake_m], 08h   ; volume label attribute
        call    fill_dta_entry
        call    frame_set_ok
        ret
.remote:
        mov     byte [bx+5], 2          ; active (rolled back on error)
        push    di
        mov     di, body_buf
        mov     dword [di], 0           ; cursor 0 = first
        mov     al, [ff_attr]
        mov     [di+4], al
        add     di, 5
        mov     si, path_buf
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        pop     bx                      ; map record
        mov     al, OP_DFIND
        call    xact_simple
        jc      .rerr
        mov     bx, [fn_slot]
        mov     eax, [rx_body]
        mov     [bx], eax               ; server cursor
        call    dta_mark_by_slot
        mov     cx, [rx_body+13]        ; name S: length word
        lea     dx, [rx_body+15]
        lea     si, [rx_body+4]         ; M
        call    fill_dta_entry
        call    frame_set_ok
        ret
.rerr:
        mov     bx, [fn_slot]
        mov     byte [bx+5], 0
        call    frame_set_error
        ret

ff_attr         db 0
ff_fake_m       times 9 db 0

; dta_mark_by_slot: BX = find slot; the letter comes from the map
; record the slot points at. (dta_mark takes the letter in AL; this
; wrapper resolves it.)
dta_mark_by_slot:
        push    bx
        push    cx
        push    dx
        movzx   cx, byte [bx+4]
        mov     ax, cx
        mov     cx, MAP_STRIDE
        mul     cx
        add     ax, map_table
        mov     bx, ax
        mov     al, [bx]
        pop     dx
        pop     cx
        pop     bx
        call    dta_mark
        ret

; w_findnext_pre: ownership for 111Ch lives in the DTA reserved
; area. CF set = not ours (chain). On success fn_slot/fn_map are
; set; fn_slot = 0FFFFh marks a dead search (answer 12h).
w_findnext_pre:
        call    get_dta
        mov     al, [es:di]
        test    al, 80h
        jz      .not_ours
        and     al, 1Fh
        push    ax
        call    find_map
        pop     ax
        jc      .dead           ; letter gone: the search is dead
        mov     [fn_map], bx
        call    get_dta
        movzx   bx, byte [es:di+1]
        test    bx, bx
        jz      .not_ours
        dec     bx
        cmp     bx, 4
        jae     .dead
        push    cx
        push    dx
        mov     ax, bx
        mov     cx, FND_STRIDE
        mul     cx
        pop     dx
        pop     cx
        add     ax, fnd_table
        mov     bx, ax
        cmp     byte [bx+5], 0
        je      .dead
        mov     [fn_slot], bx
        clc
        ret
.dead:
        mov     word [fn_slot], 0FFFFh
        clc
        ret
.not_ours:
        stc
        ret

w_findnext:
        cmp     word [fn_slot], 0FFFFh
        je      .nomore
        mov     bx, [fn_slot]
        cmp     byte [bx+5], 1
        je      .first_after_label
        ; DFIND next: stored cursor, zero attr, empty pattern
        push    di
        mov     di, body_buf
        mov     eax, [bx]
        mov     [di], eax
        mov     byte [di+4], 0
        mov     word [di+5], 0          ; empty P (u16 zero length)
        mov     cx, 7
        pop     di
        mov     bx, [fn_map]
        push    bx
        mov     al, OP_DFIND
        call    xact_simple
        pop     bx
        jc      .err
        jmp     .entry
.first_after_label:
        push    di
        mov     di, body_buf
        mov     dword [di], 0
        mov     al, [bx+6]
        mov     [di+4], al
        add     di, 5
        lea     si, [bx+8]
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        pop     di
        mov     bx, [fn_map]
        push    bx
        mov     al, OP_DFIND
        call    xact_simple
        pop     bx
        jc      .err
        mov     bx, [fn_slot]
        mov     byte [bx+5], 2
.entry:
        mov     bx, [fn_slot]
        mov     eax, [rx_body]
        mov     [bx], eax
        mov     cx, [rx_body+13]
        lea     dx, [rx_body+15]
        lea     si, [rx_body+4]
        call    fill_dta_entry
        call    frame_set_ok
        ret
.err:
        push    ax
        mov     bx, [fn_slot]
        mov     byte [bx+5], 0
        pop     ax
        call    frame_set_error
        ret
.nomore:
        mov     ax, ERR_NOMORE
        call    frame_set_error
        ret

; ---------------------------------------------------------------------------
; Front-end (private) dispatch: INT 2Fh AH=11h AL=F0h..F5h with
; BX='FD', CX='RV'. Runs on the private stack like the redirector,
; in the calling program's foreground context.
; ---------------------------------------------------------------------------

private_dispatch:
        FRGET   ax, FR_AX
        cmp     al, PV_QUERY
        je      .query
        cmp     al, PV_MAP
        je      pv_map
        cmp     al, PV_UNMAP
        je      pv_unmap
        cmp     al, PV_STATUS
        je      pv_status
        cmp     al, PV_UNLOAD
        je      pv_unload
        cmp     al, PV_RECONNECT
        je      pv_reconnect
        cmp     al, PV_MAP_CD
        je      pv_map_cd
        mov     ax, ERR_INVALID
        call    frame_set_error
        ret
.query:
        mov     ax, 0100h
        FRPUT   FR_AX, ax
        mov     ax, [resident_psp]
        FRPUT   FR_BX, ax
        call    frame_set_ok
        ret

; attach_one: BX = map record (alias already at +8). Runs ATTACH
; and stores the server's answer. CF set + AX = error on failure.
attach_one:
        push    bx
        push    di
        push    si
        lea     si, [bx+8]
        mov     di, body_buf
        call    build_p
        mov     cx, di
        sub     cx, body_buf
        mov     al, OP_ATTACH
        xor     ah, ah                  ; attach is mapping 0
        mov     si, body_buf
        mov     dx, BUDGET_ATTACH
        call    xact
        pop     si
        pop     di
        pop     bx
        jc      .out
        mov     al, [rx_body]
        mov     [bx+1], al              ; server mapping ID
        mov     al, [rx_body+1]
        mov     [bx+2], al              ; writable
        mov     eax, [rx_body+2]
        mov     [bx+4], eax             ; hidden snapshot
        clc
.out:
        ret

; cds_locate: BX = map record, AL = letter. Stores the letter's
; CDS entry address (base + letter * 88) in the record at +92.
cds_locate:
        push    ax
        push    cx
        push    dx
        movzx   cx, al
        mov     ax, 88
        mul     cx
        add     ax, [cds_off]
        mov     [bx+92], ax
        mov     ax, [cds_seg]
        mov     [bx+94], ax
        pop     dx
        pop     cx
        pop     ax
        ret

; cds_save: BX = map record. Copies 80 bytes from the record's CDS
; pointer into the record's save area.
cds_save:
        push    cx
        push    si
        push    di
        push    es
        push    ds
        les     di, [bx+92]
        mov     si, di
        mov     ax, es
        mov     ds, ax                  ; DS:SI = CDS entry
        push    cs
        pop     es
        lea     di, [bx+96]
        mov     cx, 80
        rep     movsb
        pop     ds
        pop     es
        pop     di
        pop     si
        pop     cx
        ret

; cds_restore: BX = map record. Writes the saved 80 bytes back.
cds_restore:
        push    cx
        push    si
        push    di
        push    es
        lea     si, [bx+96]
        les     di, [bx+92]
        mov     cx, 80
        rep     movsb
        pop     es
        pop     di
        pop     si
        pop     cx
        ret

; cds_write_path: BX = map record, AL = letter. Writes "X:\" + NULs
; into the CDS path field and sets the published flags.
cds_write_path:
        push    bx
        push    cx
        push    di
        push    es
        les     di, [bx+92]
        add     al, 'A'
        mov     [es:di], al
        mov     byte [es:di+1], ':'
        mov     byte [es:di+2], '\'
        xor     al, al
        push    di
        add     di, 3
        mov     cx, 64
.zero:
        mov     [es:di], al
        inc     di
        loop    .zero
        pop     di
        mov     word [es:di+CDS_FLAGS], CDS_PUBLISHED
        or      byte [bx+3], 1
        pop     es
        pop     di
        pop     cx
        pop     bx
        ret

; pv_map / pv_map_cd: caller block at FR_DS:FR_SI = {alias ASCIIZ[9], letter}.
pv_map_cd:
        mov     byte [pv_map_mode], 1
        jmp     pv_map_common
pv_map:
        mov     byte [pv_map_mode], 0
pv_map_common:
        ; read the caller's block into a resident scratch. SI is
        ; fetched while DS still names the resident segment: the
        ; FRGET macros read frame_copy through DS, so loading the
        ; caller's DS first would read the frame from the caller's
        ; segment instead (its pv_block copy read the caller's PSP).
        FRGET   si, FR_SI
        FRGET   ax, FR_DS
        push    ds
        mov     ds, ax
        mov     di, pv_block
        mov     cx, 10
.copy_block:
        mov     al, [si]
        mov     [cs:di], al
        inc     si
        inc     di
        loop    .copy_block
        pop     ds
        mov     al, [pv_block+9]        ; letter
        ; already mapped?
        push    ax
        call    find_map
        pop     ax
        jnc     .exists
        ; free slot?
        mov     bx, map_table
        mov     cx, MAX_MAP
.slot:
        cmp     byte [bx], 0FFh
        je      .have_slot
        add     bx, MAP_STRIDE
        loop    .slot
        mov     ax, ERR_TOOMANY
        call    frame_set_error
        ret
.have_slot:
        push    bx
        push    di
        push    si
        mov     byte [bx+3], 0          ; clear flags (CDS/CD/CHG)
        ; alias -> record +8, label -> record +17
        lea     di, [bx+8]
        mov     si, pv_block
.alias:
        mov     al, [si]
        mov     [di], al
        inc     si
        inc     di
        test    al, al
        jnz     .alias
        lea     di, [bx+17]
        mov     si, pv_block
.label:
        mov     al, [si]
        mov     [di], al
        inc     si
        inc     di
        test    al, al
        jnz     .label
        mov     byte [bx+26], 0         ; current directory = root
        pop     si
        pop     di
        ; session up?
        cmp     byte [sess_state], 1
        je      .attach
        call    sess_establish
        test    ax, ax
        jnz     .fail_pop
.attach:
        pop     bx
        call    attach_one
        jc      .fail
        cmp     byte [pv_map_mode], 0
        je      .publish
        call    attach_cd_info
        jc      .cd_fail
        or      byte [bx+3], MAP_FLAG_CD | MAP_FLAG_CHG
.publish:
        ; publish: locate + save the CDS, write the path, claim it
        push    bx
        mov     al, [pv_block+9]
        call    cds_locate
        call    cds_save
        mov     al, [pv_block+9]
        call    cds_write_path
        pop     bx
        mov     al, [pv_block+9]
        mov     [bx], al
        xor     ax, ax
        FRPUT   FR_AX, ax
        call    frame_set_ok
        ret
.cd_fail:
        push    ax
        ; Detach the non-CD mapping we just attached so no server slot leaks.
        mov     al, OP_DETACH
        mov     ah, [bx+1]
        xor     cx, cx
        mov     dx, BUDGET_CLEAN
        mov     word [rx_target_seg], 0
        mov     word [rx_target_off], rx_body
        call    xact
        pop     ax
        call    frame_set_error
        ret
.fail_pop:
        pop     bx
        call    frame_set_error
        ret
.fail:
        call    frame_set_error
        ret
.exists:
        mov     ax, ERR_EXISTS
        call    frame_set_error
        ret

pv_block        times 10 db 0
pv_map_mode     db 0

; pv_unmap: letter in FR_DX low byte (BX carries the signature).
pv_unmap:
        FRGET   ax, FR_DX
        call    find_map
        jc      .not_mapped
        ; live handles on this letter refuse the unmap (contract)
        push    bx
        mov     ax, bx
        sub     ax, map_table
        xor     dx, dx
        push    cx
        mov     cx, MAP_STRIDE
        div     cx
        pop     cx                      ; AL = slot index
        mov     bx, hnd_table
        mov     cx, MAX_HANDLES
.scan:
        cmp     word [bx], 0
        je      .next
        cmp     [bx+8], al
        je      .busy
.next:
        add     bx, HND_STRIDE
        loop    .scan
        pop     bx
        ; DETACH (best effort), restore the CDS, free the slot
        cmp     byte [sess_state], 1
        jne     .restore
        push    bx
        mov     al, OP_DETACH
        xor     cx, cx
        call    xact_simple
        pop     bx
.restore:
        call    cds_restore
        mov     byte [bx], 0FFh
        and     byte [bx+3], 0FEh
        xor     ax, ax
        FRPUT   FR_AX, ax
        call    frame_set_ok
        ret
.busy:
        pop     bx
        mov     ax, ERR_DENIED
        call    frame_set_error
        ret
.not_mapped:
        mov     ax, ERR_NOTFOUND
        call    frame_set_error
        ret

; pv_status: fill the caller's ES:DI with the status block:
; +0 state, +1 mapped count, +2 generation, then 4 x 20-byte
; records {letter, id, writable, flags, hidden dword, alias[9]},
; then at +84 the retained session-death evidence (FNSTACK code
; word, opcode byte) for STATUS to print.
pv_status:
        FRGET   ax, FR_ES
        mov     es, ax
        FRGET   di, FR_DI
        mov     al, [sess_state]
        mov     [es:di], al
        xor     al, al
        mov     [es:di+1], al
        mov     ax, [generation]
        mov     [es:di+2], ax
        mov     dx, di
        add     di, 4
        mov     bx, map_table
        mov     cx, MAX_MAP
.rec:
        push    cx
        mov     al, [bx]
        mov     [es:di], al
        cmp     al, 0FFh
        je      .free_rec
        push    di
        mov     di, dx
        inc     byte [es:di+1]
        pop     di
        mov     al, [bx+1]
        mov     [es:di+1], al
        mov     al, [bx+2]
        mov     [es:di+2], al
        mov     al, [bx+3]
        mov     [es:di+3], al
        mov     eax, [bx+4]
        mov     [es:di+4], eax
        push    si
        lea     si, [bx+8]
        push    di
        add     di, 8
        mov     cx, 9
.alias:
        mov     al, [si]
        mov     [es:di], al
        inc     si
        inc     di
        loop    .alias
        pop     di
        pop     si
        jmp     .rec_next
.free_rec:
        push    cx
        push    di
        xor     al, al
        mov     cx, 19
.zero:
        mov     [es:di+1], al
        inc     di
        loop    .zero
        pop     di
        pop     cx
.rec_next:
        add     bx, MAP_STRIDE
        add     di, 20
        pop     cx
        loop    .rec
        ; Last-error retention rides after the four records
        ; (block offset 84): FNSTACK code word, then opcode byte.
        mov     ax, [last_err_fn]
        mov     [es:di], ax
        mov     al, [last_err_op]
        mov     [es:di+2], al
        call    frame_set_ok
        ret

; pv_unload: refuse with letters or handles; otherwise close the
; session, unregister from FNSTACK, stop owning, and hand the old
; vector back (segment in BX, offset in CX) for the front end to
; restore and free.
pv_unload:
        mov     bx, map_table
        mov     cx, MAX_MAP
.maps:
        cmp     byte [bx], 0FFh
        jne     .busy
        add     bx, MAP_STRIDE
        loop    .maps
        mov     bx, hnd_table
        mov     cx, MAX_HANDLES
.hnds:
        cmp     word [bx], 0
        jne     .busy
        add     bx, HND_STRIDE
        loop    .hnds
        call    sess_close_stream
        mov     byte [sess_state], 0
        push    si
        mov     word [fn_req+RQ_SIZE], 24
        mov     word [fn_req+RQ_TIMEOUT], 0
        mov     word [fn_req+RQ_LOCALPORT], 0
        mov     word [fn_req+RQ_PEERPORT], 0
        mov     dword [fn_req+RQ_PEERIP], 0
        mov     dword [fn_req+RQ_DATA], 0
        mov     word [fn_req+RQ_CAPACITY], 0
        mov     word [fn_req+RQ_ACTUAL], 0
        mov     dword [fn_req+RQ_CALLBACK], 0
        mov     si, fn_req
        mov     bx, [fn_token]
        mov     al, FN_UNREGISTER
        call    fn_call
        pop     si
        mov     byte [unloaded], 1
        mov     ax, [old_int2f+2]
        FRPUT   FR_BX, ax
        mov     ax, [old_int2f]
        FRPUT   FR_CX, ax
        xor     ax, ax
        FRPUT   FR_AX, ax
        call    frame_set_ok
        ret
.busy:
        mov     ax, ERR_DENIED
        call    frame_set_error
        ret

; pv_reconnect: drop the stream and the handle/search tables, then
; re-establish and re-attach every published letter (contract
; section 5: old handles and searches never cross generations).
pv_reconnect:
        call    sess_close_stream
        mov     byte [sess_state], 0
        xor     ax, ax
        mov     bx, hnd_table
        mov     cx, MAX_HANDLES * HND_STRIDE
.clear:
        mov     [bx], al
        inc     bx
        loop    .clear
        mov     bx, fnd_table
        mov     cx, 4 * FND_STRIDE
.clear_f:
        mov     [bx], al
        inc     bx
        loop    .clear_f
        call    sess_establish
        test    ax, ax
        jnz     .fail
        mov     bx, map_table
        mov     cx, MAX_MAP
.maps:
        cmp     byte [bx], 0FFh
        je      .next
        push    bx
        push    cx
        call    attach_one
        jc      .rec_done
        test    byte [bx+3], MAP_FLAG_CD
        jz      .rec_ok
        call    attach_cd_info
        jnc     .rec_cd_chg
        ; Refresh failure is non-fatal once ATTACH succeeded: zero stale
        ; cached geometry/TOC and still assert MAP_FLAG_CHG so IOCTL 09h
        ; reports a media change rather than silently claiming unchanged.
        push    di
        call    cd_slot_ptr
        mov     cx, CD_STRIDE
.rec_zero_cd:
        mov     byte [di], 0
        inc     di
        loop    .rec_zero_cd
        pop     di
.rec_cd_chg:
        or      byte [bx+3], MAP_FLAG_CHG
.rec_ok:
        clc
.rec_done:
        pop     cx
        pop     bx
        jc      .fail
.next:
        add     bx, MAP_STRIDE
        loop    .maps
        xor     ax, ax
        FRPUT   FR_AX, ax
        call    frame_set_ok
        ret
.fail:
        call    frame_set_error
        ret

; ===========================================================================
; Phase 2 CD-ROM personality — MSCDEX (INT 2Fh AH=15h) & AX=1510h dispatcher
; ===========================================================================

cd_req_off      dw 0
cd_req_seg      dw 0
cd_dst_off      dw 0
cd_dst_seg      dw 0
cd_lba          dd 0
cd_sec_cnt      dw 0
cd_sec_off      dw 0
cd_sec_chunk    dw 0

; cd_slot_ptr: BX = map_table record -> DI = matching cd_table record.
cd_slot_ptr:
        push    ax
        push    cx
        push    dx
        mov     ax, bx
        sub     ax, map_table
        xor     dx, dx
        mov     cx, MAP_STRIDE
        div     cx
        mov     cx, CD_STRIDE
        mul     cx
        add     ax, cd_table
        mov     di, ax
        pop     dx
        pop     cx
        pop     ax
        ret

; attach_cd_info: BX = map record ([bx+1] = server mapping ID).
; Queries OP_DCDINFO (0x1F) and populates cd_table[slot]. CF=1 + AX on error.
attach_cd_info:
        push    bx
        push    cx
        push    dx
        push    si
        push    di
        mov     word [rx_target_seg], 0
        mov     word [rx_target_off], rx_body
        mov     al, OP_DCDINFO
        mov     ah, [bx+1]
        mov     si, body_buf
        xor     cx, cx
        mov     dx, BUDGET_XACT
        call    xact
        jc      .out
        cmp     word [rx_hdr+12], 17
        jb      .bad
        call    cd_slot_ptr
        mov     eax, [rx_body+0]
        mov     [di+0], eax             ; total_sectors
        mov     eax, [rx_body+6]
        mov     [di+4], eax             ; leadout_lba
        mov     dword [di+8], 0         ; head_lba = 0
        mov     eax, [rx_body+13]
        mov     [di+12], eax            ; track1_lba
        mov     al, [rx_body+4]
        mov     [di+16], al             ; first_track
        mov     al, [rx_body+5]
        mov     [di+17], al             ; last_track
        mov     al, [rx_body+12]
        mov     [di+18], al             ; track1_adr_ctrl
        mov     byte [di+19], 0
        clc
        jmp     .out
.bad:
        mov     ax, ERR_GENERAL
        stc
.out:
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; cd_count: returns CX = number of mapped CD slots, AL = lowest CD letter (0FFh if none).
cd_count:
        push    bx
        push    dx
        xor     cx, cx
        mov     dl, 0FFh
        mov     bx, map_table
        mov     dh, MAX_MAP
.loop:
        mov     al, [bx]
        cmp     al, 0FFh
        je      .next
        test    byte [bx+3], MAP_FLAG_CD
        jz      .next
        inc     cx
        cmp     al, dl
        jae     .next
        mov     dl, al
.next:
        add     bx, MAP_STRIDE
        dec     dh
        jnz     .loop
        mov     al, dl
        pop     dx
        pop     bx
        ret

; find_cd_map: AL = drive letter (0..25).
; Returns CF=0, BX = map record, DI = cd_table record if CD; else CF=1.
find_cd_map:
        call    find_map
        jc      .no
        test    byte [bx+3], MAP_FLAG_CD
        jz      .no
        call    cd_slot_ptr
        clc
        ret
.no:
        stc
        ret

; lba_to_msf: EAX = LBA -> EAX = Red Book MSF packed LE [FF, SS, MM, 00].
lba_to_msf:
        push    ebx
        push    ecx
        push    edx
        add     eax, 150
        xor     edx, edx
        mov     ecx, 75
        div     ecx
        mov     bl, dl                  ; F = (LBA + 150) % 75
        xor     edx, edx
        mov     ecx, 60
        div     ecx                     ; AL = M, DL = S
        shl     eax, 16
        mov     ah, dl                  ; SS
        mov     al, bl                  ; FF
        pop     edx
        pop     ecx
        pop     ebx
        ret

; msf_to_lba: EAX = Red Book MSF [FF, SS, MM, 00] -> EAX = LBA, CF=0 (CF=1 if invalid).
msf_to_lba:
        push    ebx
        push    ecx
        mov     bl, al                  ; F
        mov     bh, ah                  ; S
        cmp     bl, 75
        jae     .bad
        cmp     bh, 60
        jae     .bad
        shr     eax, 16
        movzx   eax, al                 ; M
        imul    eax, eax, 60
        movzx   ecx, bh
        add     eax, ecx
        imul    eax, eax, 75
        movzx   ecx, bl
        add     eax, ecx
        sub     eax, 150
        jc      .bad
        clc
        jmp     .out
.bad:
        stc
.out:
        pop     ecx
        pop     ebx
        ret

; byte_to_bcd: AL (0..99) -> packed BCD in AL. Preserves high EAX bits & other regs.
byte_to_bcd:
        push    cx
        mov     cl, ah                  ; preserve caller AH
        aam                             ; AH = AL / 10, AL = AL % 10
        shl     ah, 4
        or      al, ah
        mov     ah, cl
        pop     cx
        ret

; cd_read_sector: BX = map record, DI = cd_table record, EAX = LBA,
; [cd_dst_seg]:[cd_dst_off] = destination buffer (advanced by 2048 bytes on success).
; Returns CF=0 on success, CF=1 + AX = DOS error on failure.
cd_read_sector:
        push    ebx
        push    ecx
        push    edx
        push    esi
        push    edi
        cmp     byte [sess_state], 1
        jne     .not_ready
        cmp     eax, [di+0]             ; LBA < total_sectors?
        jae     .bad_seek
        mov     [cd_lba], eax
        mov     word [cd_sec_off], 0
.slice:
        mov     ax, 2048
        sub     ax, [cd_sec_off]
        jz      .done
        cmp     ax, CHUNK
        jbe     .cnt_ok
        mov     ax, CHUNK
.cnt_ok:
        mov     [cd_sec_chunk], ax
        ; Normalize cd_dst_seg:cd_dst_off so offset + chunk never wraps 64 KB.
        mov     dx, [cd_dst_off]
        mov     cx, dx
        shr     dx, 4
        add     [cd_dst_seg], dx
        and     cx, 0Fh
        mov     [cd_dst_off], cx
        ; Build 8-byte OP_DSECTOR body: lba:d, offset:u, count:u
        mov     eax, [cd_lba]
        mov     [body_buf+0], eax
        mov     ax, [cd_sec_off]
        mov     [body_buf+4], ax
        mov     ax, [cd_sec_chunk]
        mov     [body_buf+6], ax
        mov     ax, [cd_dst_seg]
        mov     [rx_target_seg], ax
        mov     ax, [cd_dst_off]
        mov     [rx_target_off], ax
        mov     al, OP_DSECTOR
        mov     ah, [bx+1]
        mov     si, body_buf
        mov     cx, 8
        mov     dx, BUDGET_XACT
        call    xact
        jc      .err
        mov     ax, [cd_sec_chunk]
        cmp     [rx_hdr+12], ax
        jne     .read_fault
        add     [cd_dst_off], ax
        add     [cd_sec_off], ax
        jmp     .slice
.done:
        mov     eax, [cd_lba]
        clc
        jmp     .out
.not_ready:
        mov     ax, ERR_NOTREADY
        stc
        jmp     .out
.bad_seek:
        mov     ax, ERR_SEEK
        stc
        jmp     .out
.read_fault:
        mov     ax, ERR_READFAULT
        stc
        jmp     .out
.err:
        stc
.out:
        mov     word [rx_target_seg], 0
        mov     word [rx_target_off], rx_body
        pop     edi
        pop     esi
        pop     edx
        pop     ecx
        pop     ebx
        ret

; mscdex_dispatch: INT 2Fh AH=15h handler on the private stack.
mscdex_dispatch:
        FRGET   ax, FR_AX
        cmp     al, 00h
        je      .fn_00
        cmp     al, 01h
        je      .fn_01
        cmp     al, 08h
        je      .fn_08
        cmp     al, 0Bh
        je      .fn_0b
        cmp     al, 0Ch
        je      .fn_0c
        cmp     al, 0Dh
        je      .fn_0d
        cmp     al, 10h
        je      .fn_10
        jmp     chain_onward

; 1500h: Installation check -> BX = CD count, CX = first CD letter (0=A).
.fn_00:
        call    cd_count
        test    cx, cx
        jz      .chain
        FRPUT   FR_BX, cx
        xor     ah, ah
        FRPUT   FR_CX, ax
        ret

; 1501h: Get CD-ROM drive device list -> ES:BX array of (subunit:b, off:w, seg:w).
.fn_01:
        call    cd_count
        test    cx, cx
        jz      .chain
        FRGET   es, FR_ES
        FRGET   di, FR_BX
        mov     bx, map_table
        xor     dl, dl                  ; subunit = slot index 0..3
        mov     cx, MAX_MAP
.f01_loop:
        cmp     byte [bx], 0FFh
        je      .f01_next
        test    byte [bx+3], MAP_FLAG_CD
        jz      .f01_next
        mov     [es:di], dl
        mov     word [es:di+1], cd_dev_hdr
        mov     ax, [resident_psp]
        mov     [es:di+3], ax
        add     di, 5
.f01_next:
        add     bx, MAP_STRIDE
        inc     dl
        loop    .f01_loop
        ret

; 150Bh: CD-ROM drive check -> CX = drive; BX = ADADh, AX = ADADh if CD else 0.
.fn_0b:
        call    cd_count
        test    cx, cx
        jz      .chain
        mov     ax, 0ADADh
        FRPUT   FR_BX, ax
        FRGET   cx, FR_CX
        mov     al, cl
        call    find_cd_map
        jc      .f0b_no
        mov     ax, 0ADADh
        FRPUT   FR_AX, ax
        ret
.f0b_no:
        xor     ax, ax
        FRPUT   FR_AX, ax
        ret

; 150Ch: MSCDEX version -> BX = 0217h (2.23).
.fn_0c:
        call    cd_count
        test    cx, cx
        jz      .chain
        mov     ax, 0217h
        FRPUT   FR_BX, ax
        ret

; 150Dh: Get CD-ROM drive letters -> ES:BX byte array of drive numbers (0=A).
.fn_0d:
        call    cd_count
        test    cx, cx
        jz      .chain
        FRGET   es, FR_ES
        FRGET   di, FR_BX
        mov     bx, map_table
        mov     cx, MAX_MAP
.f0d_loop:
        mov     al, [bx]
        cmp     al, 0FFh
        je      .f0d_next
        test    byte [bx+3], MAP_FLAG_CD
        jz      .f0d_next
        mov     [es:di], al
        inc     di
.f0d_next:
        add     bx, MAP_STRIDE
        loop    .f0d_loop
        ret

; 1508h: Absolute disk read -> CX=drive, SI:DI=start LBA, DX=count, ES:BX=buf.
.fn_08:
        FRGET   cx, FR_CX
        mov     al, cl
        call    find_cd_map
        jc      .chain
        FRGET   ax, FR_ES
        mov     [cd_dst_seg], ax
        FRGET   ax, FR_BX
        mov     [cd_dst_off], ax
        FRGET   cx, FR_DX               ; sector count
        mov     [cd_sec_cnt], cx
        FRGET   ax, FR_SI               ; LBA high word
        shl     eax, 16
        FRGET   ax, FR_DI               ; LBA low word
.f08_loop:
        cmp     word [cd_sec_cnt], 0
        je      .f08_ok
        call    cd_read_sector
        jc      .f08_err
        inc     eax
        mov     [di+8], eax             ; update head_lba
        dec     word [cd_sec_cnt]
        jmp     .f08_loop
.f08_ok:
        call    frame_set_ok
        ret
.f08_err:
        call    frame_set_error
        ret

.chain:
        jmp     chain_onward

; 1510h: Send device driver request (SPEC §6.2).
; CX = drive letter (0=A), ES:BX -> DOS device driver request header.
.fn_10:
        FRGET   cx, FR_CX
        mov     al, cl
        call    find_cd_map
        jc      .chain
        FRGET   ax, FR_ES
        mov     [cd_req_seg], ax
        FRGET   ax, FR_BX
        mov     [cd_req_off], ax
        mov     es, [cd_req_seg]
        mov     si, [cd_req_off]
        mov     al, [es:si+2]           ; request command code
        cmp     al, 03h                 ; IOCTL Input
        je      .req_ioctl_in
        cmp     al, 80h                 ; READ LONG
        je      .req_read_long
        cmp     al, 82h                 ; READ LONG PREFETCH
        je      .req_done_ok
        cmp     al, 83h                 ; SEEK
        je      .req_seek
        cmp     al, 84h                 ; PLAY AUDIO (Phase 3 hook)
        je      .req_phase3_audio
        cmp     al, 85h                 ; STOP AUDIO (Phase 3 hook)
        je      .req_phase3_audio
        cmp     al, 88h                 ; RESUME AUDIO (Phase 3 hook)
        je      .req_phase3_audio
.req_phase3_audio:
.req_unknown:
        mov     ax, 8103h               ; Done | Error | Unknown command
        jmp     .req_finish

.req_done_ok:
        mov     ax, 0100h               ; Done
.req_finish:
        mov     es, [cd_req_seg]
        mov     si, [cd_req_off]
        mov     [es:si+3], ax
        call    frame_set_ok
        ret

; --- 1510h cmd 03h: IOCTL Input ---
.req_ioctl_in:
        ; Control block far pointer at req[+0Eh] (off) / req[+10h] (seg).
        mov     ax, [es:si+0Eh]
        mov     dx, [es:si+10h]
        mov     es, dx
        mov     si, ax                  ; ES:SI -> IOCTL control block
        mov     al, [es:si]             ; IOCTL subfunction code
        cmp     al, 00h                 ; Return Device Header Address
        je      .io_00
        cmp     al, 01h                 ; Location of Head
        je      .io_01
        cmp     al, 06h                 ; Device Status
        je      .io_06
        cmp     al, 07h                 ; Return Sector Size
        je      .io_07
        cmp     al, 08h                 ; Return Volume Size
        je      .io_08
        cmp     al, 09h                 ; Media Changed
        je      .io_09
        cmp     al, 0Ah                 ; Audio Disc Info (TOC header)
        je      .io_0a
        cmp     al, 0Bh                 ; Audio Track Info
        je      .io_0b
        cmp     al, 0Ch                 ; Audio Q-Channel Info
        je      .io_0c
        jmp     .req_unknown

.io_00:
        mov     word [es:si+1], cd_dev_hdr
        mov     ax, [resident_psp]
        mov     [es:si+3], ax
        jmp     .req_done_ok

.io_01:
        mov     eax, [di+8]             ; head_lba
        cmp     byte [es:si+1], 0       ; 0 = HSG, 1 = Red Book MSF
        je      .io_01_store
        cmp     byte [es:si+1], 1
        jne     .req_unknown
        call    lba_to_msf
.io_01_store:
        mov     [es:si+2], eax
        jmp     .req_done_ok

.io_06:
        ; Bit 9 (0200h): supports HSG & Red Book addressing; cooked data, door closed.
        mov     dword [es:si+1], 00000200h
        jmp     .req_done_ok

.io_07:
        cmp     byte [es:si+1], 0       ; mode 0 = cooked 2048 B
        jne     .req_unknown
        mov     word [es:si+2], 2048
        jmp     .req_done_ok

.io_08:
        mov     eax, [di+0]             ; total_sectors
        mov     [es:si+1], eax
        jmp     .req_done_ok

.io_09:
        test    byte [bx+3], MAP_FLAG_CHG
        jz      .io_09_same
        and     byte [bx+3], ~MAP_FLAG_CHG
        mov     byte [es:si+1], 0FFh    ; media changed
        jmp     .req_done_ok
.io_09_same:
        mov     byte [es:si+1], 01h     ; media unchanged
        jmp     .req_done_ok

.io_0a:
        mov     al, [di+16]             ; first_track
        mov     [es:si+1], al
        mov     al, [di+17]             ; last_track
        mov     [es:si+2], al
        mov     eax, [di+4]             ; leadout_lba -> Red Book MSF
        call    lba_to_msf
        mov     [es:si+3], eax
        jmp     .req_done_ok

.io_0b:
        mov     al, [es:si+1]           ; requested track number
        cmp     al, [di+16]             ; matches track 1?
        jne     .io_bad_track
        mov     eax, [di+12]            ; track1_lba -> Red Book MSF
        call    lba_to_msf
        mov     [es:si+2], eax
        mov     al, [di+18]             ; track1_adr_ctrl (0x14)
        mov     [es:si+6], al
        jmp     .req_done_ok
.io_bad_track:
        mov     ax, 8108h               ; Done | Error | Sector/track not found
        jmp     .req_finish

.io_0c:
        mov     al, [di+18]             ; adr_ctrl
        mov     [es:si+1], al
        mov     al, [di+16]             ; track number (BCD per Red Book Q-channel)
        call    byte_to_bcd
        mov     [es:si+2], al
        mov     byte [es:si+3], 01h     ; point/index = 01 (BCD)
        mov     eax, [di+8]             ; head_lba -> MSF, then BCD-encode F/S/M
        call    lba_to_msf              ; AL=F, AH=S, EAX[23:16]=M
        push    eax
        call    byte_to_bcd
        mov     [es:si+6], al           ; rel F (BCD)
        mov     [es:si+10], al          ; abs F (BCD)
        pop     eax
        push    eax
        mov     al, ah
        call    byte_to_bcd
        mov     [es:si+5], al           ; rel S (BCD)
        mov     [es:si+9], al           ; abs S (BCD)
        pop     eax
        shr     eax, 16
        call    byte_to_bcd
        mov     [es:si+4], al           ; rel M (BCD)
        mov     byte [es:si+7], 0       ; zero byte
        mov     [es:si+8], al           ; abs M (BCD)
        jmp     .req_done_ok

; --- 1510h cmd 80h: READ LONG ---
.req_read_long:
        cmp     byte [es:si+18h], 0     ; read mode 0 = cooked 2048 B only
        jne     .req_unknown
        mov     ax, [es:si+0Eh]
        mov     [cd_dst_off], ax
        mov     ax, [es:si+10h]
        mov     [cd_dst_seg], ax
        mov     ax, [es:si+12h]
        mov     [cd_sec_cnt], ax
        mov     eax, [es:si+14h]        ; start sector (HSG or Red Book MSF)
        mov     dl, [es:si+0Dh]         ; addressing mode
        cmp     dl, 0
        je      .rl_lba_ok
        cmp     dl, 1
        jne     .req_unknown
        call    msf_to_lba
        jc      .req_bad_sec
.rl_lba_ok:
        cmp     word [cd_sec_cnt], 0
        je      .req_done_ok
        call    cd_read_sector
        jc      .rl_err
        inc     eax
        mov     [di+8], eax             ; advance head_lba
        dec     word [cd_sec_cnt]
        jmp     .rl_lba_ok
.rl_err:
        cmp     ax, ERR_SEEK
        je      .req_bad_sec
        mov     ax, 810Bh               ; Done | Error | Read fault
        jmp     .req_finish

; --- 1510h cmd 83h: SEEK ---
.req_seek:
        mov     eax, [es:si+14h]        ; target sector (HSG or Red Book MSF)
        mov     dl, [es:si+0Dh]         ; addressing mode
        cmp     dl, 0
        je      .sk_lba_ok
        cmp     dl, 1
        jne     .req_unknown
        call    msf_to_lba
        jc      .req_bad_sec
.sk_lba_ok:
        cmp     eax, [di+0]             ; LBA < total_sectors?
        jae     .req_bad_sec
        mov     [di+8], eax             ; head_lba = LBA
        jmp     .req_done_ok

.req_bad_sec:
        mov     ax, 8108h               ; Done | Error | Sector not found
        jmp     .req_finish

; ===========================================================================
; Transient front end. Everything below resident_end is discarded
; when LOAD goes resident. DOS services are freely used here: this
; code only ever runs as an ordinary foreground program.
; ===========================================================================

resident_end:

transient_start:
        mov     [resident_psp], cs
        ; --- tokenize the command line (PSP:81h, CR-terminated) ---
        mov     si, 81h
        call    skip_spaces
        mov     di, tok_buf
        call    get_token               ; verb
        cmp     byte [tok_buf], 0
        je      usage_exit
        ; The verb dispatch below walks SI through tok_buf while
        ; comparing, so the command-tail position must be saved
        ; here: the arg-taking commands (MAP, UNMAP) resume from
        ; tail_ptr, not from wherever streq left SI.
        mov     [tail_ptr], si
        ; --- dispatch on the verb ---
        mov     si, tok_buf
        mov     di, str_LOAD
        call    streq
        je      cmd_load
        mov     si, tok_buf
        mov     di, str_MAP
        call    streq
        je      cmd_map
        mov     si, tok_buf
        mov     di, str_UNMAP
        call    streq
        je      cmd_unmap
        mov     si, tok_buf
        mov     di, str_STATUS
        call    streq
        je      cmd_status
        mov     si, tok_buf
        mov     di, str_UNLOAD
        call    streq
        je      cmd_unload
        mov     si, tok_buf
        mov     di, str_RECONNECT
        call    streq
        je      cmd_reconnect
        jmp     usage_exit

; ---------------------------------------------------------------------------
; Small transient helpers
; ---------------------------------------------------------------------------

print:                          ; DS:DX = ASCIIZ... DOS wants '$'
        push    ax
        push    si
        mov     si, dx
.p:
        cmp     byte [si], 0
        je      .done
        mov     dl, [si]
        mov     ah, 02h
        int     21h
        inc     si
        jmp     .p
.done:
        pop     si
        pop     ax
        ret

print_crlf:
        push    dx
        mov     dx, str_crlf
        call    print
        pop     dx
        ret

exit_ok:
        mov     ax, 4C00h
        int     21h
exit_err:
        mov     ax, 4C01h
        int     21h

skip_spaces:                    ; DS:SI -> first non-space
        cmp     byte [si], ' '
        je      .s
        cmp     byte [si], 9
        je      .s
        ret
.s:
        inc     si
        jmp     skip_spaces

get_token:                      ; DS:SI -> token (uppercased) at
                                ; DS:DI, NUL-terminated; SI advances
        xor     cx, cx
.t:
        mov     al, [si]
        cmp     al, ' '
        je      .done
        cmp     al, 9
        je      .done
        cmp     al, 0Dh
        je      .done
        cmp     al, 0
        je      .done
        cmp     cx, 15
        jae     .skip
        cmp     al, 'a'
        jb      .store
        cmp     al, 'z'
        ja      .store
        sub     al, 20h
.store:
        mov     [di], al
        inc     di
        inc     cx
.skip:
        inc     si
        jmp     .t
.done:
        mov     byte [di], 0
        ret

streq:                          ; DS:SI vs DS:DI ASCIIZ -> ZF set if equal
        push    ax
        push    si
        push    di
.l:
        mov     al, [si]
        cmp     al, [di]
        jne     .ne
        test    al, al
        jz      .eq
        inc     si
        inc     di
        jmp     .l
.eq:
        pop     di
        pop     si
        pop     ax
        xor     ax, ax
        ret
.ne:
        pop     di
        pop     si
        pop     ax
        or      ax, 1
        ret

usage_exit:
        mov     dx, msg_usage
        call    print
        jmp     exit_err

; resident_present -> AX = resident segment, CF set when absent.
resident_present:
        push    bx
        push    cx
        mov     ax, 1100h + PV_QUERY
        mov     bx, PV_SIG_BX
        mov     cx, PV_SIG_CX
        int     2Fh
        cmp     ax, 0100h
        jne     .no
        mov     ax, bx
        pop     cx
        pop     bx
        clc
        ret
.no:
        pop     cx
        pop     bx
        stc
        ret

need_resident:
        call    resident_present
        jnc     .ok
        mov     dx, msg_notloaded
        call    print
        jmp     exit_err
.ok:
        ret

; ---------------------------------------------------------------------------
; LOAD
; ---------------------------------------------------------------------------

cmd_load:
        call    resident_present
        jc      .fresh
        mov     dx, msg_already
        call    print
        jmp     exit_ok
.fresh:
        call    load_config             ; fills server/key/maps
        jc      exit_err                ; (message already printed)
        ; --- FNSTACK: query, capabilities, register ---
        mov     ax, 0D700h
        int     2Fh
        cmp     ax, 0D7FFh
        jne     .no_stack
        cmp     bx, 4E46h               ; 'NF'
        jne     .no_stack
        cmp     cx, 5453h               ; 'TS'
        jne     .no_stack
        cmp     dx, 0100h
        jne     .no_stack
        mov     ax, 0D701h
        int     2Fh
        test    ax, ax
        jnz     .no_stack
        and     bx, FN_CAPS_NEEDED
        cmp     bx, FN_CAPS_NEEDED
        jne     .no_stack
        ; register as consumer 2 (FNDRIVE); the token is whatever
        ; FNSTACK hands back — never assume it equals the ID.
        push    si
        mov     si, fn_req
        mov     word [fn_req+RQ_SIZE], 24
        mov     word [fn_req+RQ_TIMEOUT], 0
        mov     cx, 2
        mov     ax, 0D702h
        int     2Fh
        pop     si
        test    ax, ax
        jnz     .no_stack
        mov     [fn_token], bx
        ; --- kernel pointers: SDA and the CDS array ---
        mov     ax, 5D06h
        int     21h                     ; DS:SI = SDA
        ; The stores need CS overrides: DS is the SDA segment now,
        ; so a plain [sda_seg] store would write into the SDA.
        mov     [cs:sda_seg], ds
        mov     [cs:sda_off], si
        push    cs
        pop     ds
        mov     ah, 52h
        int     21h                     ; ES:BX = List of Lists
        mov     ax, [es:bx+16h]
        mov     [cds_off], ax
        mov     ax, [es:bx+18h]
        mov     [cds_seg], ax
        ; --- DOS version + code page for DRIVE 1 ---
        mov     ah, 30h
        int     21h
        mov     [dos_major], al
        mov     [dos_minor], ah
        mov     ax, 6601h
        int     21h
        jc      .cp_done
        mov     [codepage], bx
.cp_done:
        ; --- install the INT 2Fh handler ---
        mov     ax, 352Fh
        int     21h
        mov     [old_int2f], bx
        mov     [old_int2f+2], es
        push    cs
        pop     ds
        mov     dx, int2f_handler
        mov     ax, 252Fh
        int     21h
        ; --- auto-MAP the configured letters ---
        xor     bx, bx
.map_loop:
        cmp     bl, [cfg_map_count]
        jae     .maps_done
        push    bx
        call    do_map_cfg              ; BX = index; prints result
        pop     bx
        inc     bx
        jmp     .map_loop
.maps_done:
        mov     dx, msg_loaded
        call    print
        ; --- go resident: keep everything below resident_end ---
        mov     dx, resident_end
        add     dx, 15
        shr     dx, 4
        mov     ax, 3100h
        int     21h
.no_stack:
        mov     dx, msg_nostack
        call    print
        jmp     exit_err

; do_map_cfg: BX = config map index. Issues PV_MAP for it and
; prints the outcome line.
do_map_cfg:
        push    bx
        mov     ax, bx
        mov     cx, 10
        mul     cx
        add     ax, cfg_maps
        mov     si, ax                  ; {alias[9], letter}
        mov     ax, 1100h + PV_MAP
        mov     bx, PV_SIG_BX
        mov     cx, PV_SIG_CX
        int     2Fh
        pop     bx
        jc      .fail                   ; CF via the handler's flags?
        ; the private call reports through AX + CF in the caller's
        ; flags image; INT makes that our live CF here.
        test    ax, ax
        jnz     .fail_ax
        ret
.fail:
        mov     ax, 15h                 ; session unavailable
.fail_ax:
        push    ax
        mov     dx, msg_mapfail
        call    print
        pop     ax
        call    print_hex2
        call    print_crlf
        ret

print_hex2:                     ; AL -> two hex digits
        push    ax
        push    cx
        push    dx
        mov     cx, 2
        mov     ah, al
.d:
        rol     ah, 4
        mov     dl, ah
        and     dl, 0Fh
        add     dl, '0'
        cmp     dl, '9'
        jbe     .p
        add     dl, 7
.p:
        push    ax
        push    cx
        mov     ah, 02h
        int     21h
        pop     cx
        pop     ax
        loop    .d
        pop     dx
        pop     cx
        pop     ax
        ret

; ---------------------------------------------------------------------------
; Configuration: FNDRIVE.CFG (current directory, else
; \FNDRIVE\FNDRIVE.CFG) with lines:
;   SERVER 192.168.2.148
;   PORT 8023
;   KEYFILE C:\FNDRIVE\DRIVE.KEY
;   MAP GAMES N
; and the key file holding the selected role profile's 32 hex
; characters. The key is read into resident memory only — it is
; never printed (FerricNet's standing rule for key material).
; ---------------------------------------------------------------------------

load_config:
        mov     dx, cfg_name1
        call    read_file               ; -> cfg_buf, AX = length
        jnc     .have
        mov     dx, cfg_name2
        call    read_file
        jnc     .have
        mov     dx, msg_nocfg
        call    print
        stc
        ret
.have:
        mov     [cfg_len], ax
        mov     byte [cfg_map_count], 0
        mov     word [cfg_ptr], 0
.parse:
        call    cfg_next_line           ; DS:SI line, CX len, CF=end
        jc      .parsed
        call    cfg_line
        jmp     .parse
.parsed:
        cmp     byte [cfg_keyfile], 0
        je      .nokey
        call    load_key
        jc      .nokey
        clc
        ret
.nokey:
        mov     dx, msg_nokey
        call    print
        stc
        ret

; read_file: DS:DX = name -> file bytes at cfg_buf, AX = length.
; (Configuration files are small; 2048 bytes is the cap.)
read_file:
        push    bx
        push    cx
        push    dx
        mov     ax, 3D00h
        int     21h
        jc      .out
        mov     bx, ax
        mov     dx, cfg_buf
        mov     cx, 2048
        mov     ah, 3Fh
        int     21h
        push    ax
        mov     ah, 3Eh
        int     21h
        pop     ax
        clc
.out:
        pop     dx
        pop     cx
        pop     bx
        ret

; load_key: read cfg_keyfile, take the first 32 hex characters
; (whitespace ignored) into auth_key.
load_key:
        push    bx
        push    cx
        push    dx
        push    si
        push    di
        mov     dx, cfg_keyfile
        mov     ax, 3D00h
        int     21h
        jc      .fail
        mov     bx, ax
        mov     dx, key_buf
        mov     cx, 128
        mov     ah, 3Fh
        int     21h
        push    ax
        mov     ah, 3Eh
        int     21h
        pop     cx                      ; bytes read
        mov     si, key_buf
        mov     di, auth_key
        xor     dx, dx                  ; hex chars collected
.scan:
        test    cx, cx
        jz      .check
        dec     cx
        mov     al, [si]
        inc     si
        cmp     al, ' '
        je      .scan
        cmp     al, 9
        je      .scan
        cmp     al, 0Dh
        je      .scan
        cmp     al, 0Ah
        je      .scan
        ; must be a hex digit
        cmp     al, '0'
        jb      .fail2
        cmp     al, '9'
        jbe     .take
        cmp     al, 'A'
        jb      .fail2
        cmp     al, 'F'
        jbe     .take
        cmp     al, 'a'
        jb      .fail2
        cmp     al, 'f'
        ja      .fail2
.take:
        cmp     dx, 32
        jae     .check
        mov     [di], al
        inc     di
        inc     dx
        jmp     .scan
.check:
        cmp     dx, 32
        jne     .fail2
        mov     byte [di], 0
        clc
        jmp     .out
.fail2:
        stc
        jmp     .out
.fail:
        stc
.out:
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; cfg_next_line: returns DS:SI = the next line with CX = its length
; (trailing CR stripped) and advances cfg_ptr past the LF; CF set
; at the end of the buffer.
cfg_ptr         dw 0
cfg_line_start  dw 0
cfg_next_line:
        mov     ax, [cfg_ptr]
        cmp     ax, [cfg_len]
        jae     .end
        mov     si, cfg_buf
        add     si, ax
        mov     [cfg_line_start], si
        xor     cx, cx
.scan:
        mov     ax, [cfg_ptr]
        add     ax, cx
        cmp     ax, [cfg_len]
        jae     .tail
        cmp     byte [si], 0Ah
        je      .nl
        inc     si
        inc     cx
        jmp     .scan
.nl:
        mov     ax, [cfg_ptr]
        add     ax, cx
        inc     ax                      ; past the LF
        mov     [cfg_ptr], ax
        jmp     .strip
.tail:
        mov     ax, [cfg_ptr]
        add     ax, cx
        mov     [cfg_ptr], ax
.strip:
        test    cx, cx
        jz      .ok
        mov     bx, cx
        dec     bx
        mov     si, [cfg_line_start]
        cmp     byte [si+bx], 0Dh
        jne     .ok
        dec     cx
.ok:
        mov     si, [cfg_line_start]
        clc
        ret
.end:
        stc
        ret

; cfg_line: DS:SI = line, CX = length. Parses one directive.
cfg_line:
        push    bx
        push    cx
        push    dx
        push    si
        push    di
        ; copy the line into line_work, NUL-terminated, uppercased
        mov     di, line_work
        xor     bx, bx
.copy:
        test    cx, cx
        jz      .copied
        mov     al, [si]
        cmp     al, 'a'
        jb      .st
        cmp     al, 'z'
        ja      .st
        sub     al, 20h
.st:
        mov     [di], al
        inc     si
        inc     di
        dec     cx
        inc     bx
        cmp     bx, 120
        jb      .copy
.copied:
        mov     byte [di], 0
        mov     si, line_work
        call    skip_spaces
        cmp     byte [si], 0
        je      .done
        cmp     byte [si], '#'
        je      .done
        cmp     byte [si], ';'
        je      .done
        mov     di, tok_buf
        call    get_token
        ; SERVER
        push    si
        mov     si, tok_buf
        mov     di, kw_SERVER
        call    streq
        pop     si
        je      .k_server
        push    si
        mov     si, tok_buf
        mov     di, kw_PORT
        call    streq
        pop     si
        je      .k_port
        push    si
        mov     si, tok_buf
        mov     di, kw_KEYFILE
        call    streq
        pop     si
        je      .k_keyfile
        push    si
        mov     si, tok_buf
        mov     di, kw_MAP
        call    streq
        pop     si
        je      .k_map
        jmp     .done
.k_server:
        call    skip_spaces
        call    parse_ip
        jmp     .done
.k_port:
        call    skip_spaces
        call    parse_dec
        mov     [server_port], ax
        jmp     .done
.k_keyfile:
        call    skip_spaces
        mov     di, cfg_keyfile
.copy_path:
        mov     al, [si]
        cmp     al, ' '
        je      .path_done
        cmp     al, 9
        je      .path_done
        test    al, al
        jz      .path_done
        mov     [di], al
        inc     si
        inc     di
        jmp     .copy_path
.path_done:
        mov     byte [di], 0
        jmp     .done
.k_map:
        call    skip_spaces
        mov     di, tok_buf
        call    get_token               ; alias (already uppercase)
        movzx   bx, byte [cfg_map_count]
        cmp     bx, 4
        jae     .done
        push    si
        mov     ax, bx
        mov     cx, 10
        mul     cx
        add     ax, cfg_maps
        mov     di, ax
        mov     si, tok_buf
        mov     cx, 8                   ; alias field is 8 chars + NUL
.copy_alias:
        mov     al, [si]
        test    al, al
        jz      .alias_done
        mov     [di], al
        inc     si
        inc     di
        loop    .copy_alias
.alias_done:
        mov     byte [di], 0
        pop     si
        call    skip_spaces
        mov     di, tok_buf
        call    get_token               ; letter, maybe "N:"
        mov     al, [tok_buf]
        sub     al, 'A'
        push    ax                      ; the index math below loads
        ; AX for the multiply, which would destroy the letter in AL
        movzx   cx, byte [cfg_map_count]
        mov     ax, cx
        mov     cx, 10
        mul     cx
        add     ax, cfg_maps
        mov     bx, ax
        pop     ax
        mov     [bx+9], al
        inc     byte [cfg_map_count]
.done:
        pop     di
        pop     si
        pop     dx
        pop     cx
        pop     bx
        ret

; parse_ip: DS:SI = "a.b.c.d" -> server_ip.
parse_ip:
        push    bx
        push    cx
        mov     bx, server_ip
        mov     cx, 4
.octet:
        call    parse_dec
        mov     [bx], al
        inc     bx
        cmp     byte [si], '.'
        jne     .last
        inc     si
        loop    .octet
        jmp     .out
.last:
        pop     cx
        pop     bx
        ret
.out:
        pop     cx
        pop     bx
        ret

; parse_dec: DS:SI -> AX = unsigned decimal; SI stops at the first
; non-digit.
parse_dec:
        push    bx
        push    cx
        xor     ax, ax
        xor     cx, cx
.d:
        mov     bl, [si]
        cmp     bl, '0'
        jb      .done
        cmp     bl, '9'
        ja      .done
        sub     bl, '0'
        mov     bh, 0
        push    bx
        mov     bx, 10
        mul     bx
        pop     bx
        add     ax, bx
        inc     si
        jmp     .d
.done:
        pop     cx
        pop     bx
        ret

; ---------------------------------------------------------------------------
; MAP / UNMAP / STATUS / UNLOAD / RECONNECT (resident already loaded)
; ---------------------------------------------------------------------------

cmd_map:
        call    need_resident
        mov     si, [tail_ptr]          ; resume the command tail
        call    skip_spaces
        mov     di, tok_buf
        call    get_token               ; alias
        cmp     byte [tok_buf], 0
        je      usage_exit
        ; copy alias into the private block (9 bytes max incl NUL).
        ; SI walks tok_buf during the copy, so the command-tail
        ; pointer get_token left in SI is saved and restored first:
        ; the letter argument is read from the tail, not from the
        ; end of the alias token.
        push    si
        mov     si, tok_buf
        mov     di, pv_block
        mov     cx, 8
.ca:
        mov     al, [si]
        test    al, al
        jz      .ca_done
        mov     [di], al
        inc     si
        inc     di
        loop    .ca
.ca_done:
        mov     byte [di], 0
        pop     si
        ; letter argument
        call    skip_spaces
        mov     di, tok_buf
        call    get_token
        mov     al, [tok_buf]
        cmp     al, 'A'
        jb      usage_exit
        cmp     al, 'Z'
        ja      usage_exit
        sub     al, 'A'
        mov     [pv_block+9], al
        mov     dx, 1100h + PV_MAP
        ; optional third token: "CD" selects Phase 2 MSCDEX personality
        call    skip_spaces
        mov     di, tok_buf
        call    get_token
        cmp     byte [tok_buf], 0
        je      .do_map
        cmp     word [tok_buf], 'CD'
        jne     usage_exit
        cmp     byte [tok_buf+2], 0
        jne     usage_exit
        mov     dx, 1100h + PV_MAP_CD
.do_map:
        ; issue the private call
        mov     si, pv_block
        mov     ax, dx
        mov     bx, PV_SIG_BX
        mov     cx, PV_SIG_CX
        int     2Fh
        jc      .fail
        test    ax, ax
        jnz     .fail_ax
        mov     dx, msg_mapok
        call    print
        jmp     exit_ok
.fail:
        mov     ax, ERR_NOTREADY
.fail_ax:
        push    ax
        mov     dx, msg_mapfail
        call    print
        pop     ax
        call    print_hex2
        call    print_crlf
        jmp     exit_err

cmd_unmap:
        call    need_resident
        mov     si, [tail_ptr]          ; resume the command tail
        call    skip_spaces
        mov     di, tok_buf
        call    get_token
        mov     al, [tok_buf]
        cmp     al, 'A'
        jb      usage_exit
        cmp     al, 'Z'
        ja      usage_exit
        sub     al, 'A'
        mov     dl, al                  ; letter rides in DL; BX is
        xor     dh, dh                  ; the signature and stays whole
        mov     bx, PV_SIG_BX
        mov     cx, PV_SIG_CX
        mov     ax, 1100h + PV_UNMAP
        int     2Fh
        jc      .fail
        test    ax, ax
        jnz     .fail_ax
        mov     dx, msg_unmapok
        call    print
        jmp     exit_ok
.fail:
        mov     ax, ERR_NOTREADY
.fail_ax:
        push    ax
        mov     dx, msg_mapfail
        call    print
        pop     ax
        call    print_hex2
        call    print_crlf
        jmp     exit_err

cmd_status:
        call    need_resident
        mov     di, status_buf
        push    cs
        pop     es
        mov     ax, 1100h + PV_STATUS
        mov     bx, PV_SIG_BX
        mov     cx, PV_SIG_CX
        int     2Fh
        ; session line
        mov     dx, msg_sess
        call    print
        mov     al, [status_buf]
        cmp     al, 1
        je      .up
        cmp     al, 2
        je      .failed
        mov     dx, msg_down
        jmp     .sess_print
.up:
        mov     dx, msg_up
        jmp     .sess_print
.failed:
        mov     dx, msg_failed
.sess_print:
        call    print
        call    print_crlf
        ; A failed session says why it died, when the resident
        ; retained a cause (block offsets 84/86).
        cmp     byte [status_buf], 2
        jne     .no_lasterr
        cmp     word [status_buf+84], 0
        je      .no_lasterr
        mov     dx, msg_lasterr
        call    print
        mov     ax, [status_buf+84]
        push    ax
        mov     al, ah
        call    print_hex2
        pop     ax
        call    print_hex2
        mov     dx, msg_lasterr_op
        call    print
        mov     al, [status_buf+86]
        call    print_hex2
        call    print_crlf
.no_lasterr:
        ; one line per mapped letter
        mov     bx, status_buf+4
        mov     cx, 4
.rec:
        cmp     byte [bx], 0FFh
        je      .next
        mov     al, [bx]
        add     al, 'A'
        push    bx
        push    cx
        mov     dl, al
        mov     ah, 02h
        int     21h
        mov     dx, msg_colon
        call    print
        pop     cx
        pop     bx
        push    bx
        push    cx
        lea     dx, [bx+8]              ; alias (NUL-terminated)
        call    print
        mov     dx, msg_hidden
        call    print
        pop     cx
        pop     bx
        push    bx
        push    cx
        mov     ax, [bx+4]              ; hidden, low word is plenty
        call    print_dec
        call    print_crlf
        pop     cx
        pop     bx
.next:
        add     bx, 20
        loop    .rec
        jmp     exit_ok

print_dec:                      ; AX -> decimal
        push    ax
        push    bx
        push    cx
        push    dx
        xor     cx, cx
        mov     bx, 10
.d:
        xor     dx, dx
        div     bx
        push    dx
        inc     cx
        test    ax, ax
        jnz     .d
.e:
        pop     dx
        add     dl, '0'
        push    ax
        push    cx
        mov     ah, 02h
        int     21h
        pop     cx
        pop     ax
        loop    .e
        pop     dx
        pop     cx
        pop     bx
        pop     ax
        ret

cmd_unload:
        call    resident_present
        jc      .notloaded
        mov     [res_seg], ax
        ; Refuse before changing resident state if a later TSR owns the vector.
        mov     ax, 352Fh
        int     21h
        mov     ax, es
        cmp     ax, [res_seg]
        jne     .fail
        cmp     bx, int2f_handler
        jne     .fail
        mov     ax, 1100h + PV_UNLOAD
        mov     bx, PV_SIG_BX
        mov     cx, PV_SIG_CX
        int     2Fh
        jc      .fail
        test    ax, ax
        jnz     .fail_ax
        ; BX = old handler segment, CX = old handler offset
        mov     dx, cx
        mov     ds, bx
        mov     ax, 252Fh
        int     21h
        push    cs
        pop     ds
        ; free the environment, then the resident block itself
        mov     es, [res_seg]
        mov     es, [es:2Ch]
        mov     ah, 49h
        int     21h
        mov     es, [res_seg]
        mov     ah, 49h
        int     21h
        mov     dx, msg_unloaded
        call    print
        jmp     exit_ok
.notloaded:
        mov     dx, msg_notloaded
        call    print
        jmp     exit_err
.fail:
        mov     ax, ERR_NOTREADY
.fail_ax:
        push    ax
        mov     dx, msg_mapfail
        call    print
        pop     ax
        call    print_hex2
        call    print_crlf
        jmp     exit_err

cmd_reconnect:
        call    need_resident
        mov     ax, 1100h + PV_RECONNECT
        mov     bx, PV_SIG_BX
        mov     cx, PV_SIG_CX
        int     2Fh
        jc      .fail
        test    ax, ax
        jnz     .fail_ax
        mov     dx, msg_reconn
        call    print
        jmp     exit_ok
.fail:
        mov     ax, ERR_NOTREADY
.fail_ax:
        push    ax
        mov     dx, msg_mapfail
        call    print
        pop     ax
        call    print_hex2
        call    print_crlf
        jmp     exit_err

; ---------------------------------------------------------------------------
; Transient data
; ---------------------------------------------------------------------------

str_LOAD        db "LOAD", 0
str_MAP         db "MAP", 0
str_UNMAP       db "UNMAP", 0
str_STATUS      db "STATUS", 0
str_UNLOAD      db "UNLOAD", 0
str_RECONNECT   db "RECONNECT", 0
kw_SERVER       db "SERVER", 0
kw_PORT         db "PORT", 0
kw_KEYFILE      db "KEYFILE", 0
kw_MAP          db "MAP", 0

msg_usage       db "FNDRIVE LOAD | MAP <alias> <letter>: | UNMAP <letter>: | STATUS | UNLOAD | RECONNECT", 0Dh, 0Ah, 0
msg_notloaded   db "FNDRIVE is not loaded.", 0Dh, 0Ah, 0
msg_already     db "FNDRIVE is already loaded.", 0Dh, 0Ah, 0
msg_loaded      db "FNDRIVE loaded.", 0Dh, 0Ah, 0
msg_nostack     db "FNSTACK not found, wrong version, or registration refused.", 0Dh, 0Ah, 0
msg_nocfg       db "FNDRIVE.CFG not found.", 0Dh, 0Ah, 0
msg_nokey       db "KEYFILE missing or not 32 hex characters.", 0Dh, 0Ah, 0
msg_mapok       db "Mapped.", 0Dh, 0Ah, 0
msg_unmapok     db "Unmapped.", 0Dh, 0Ah, 0
msg_mapfail     db "FNDRIVE error ", 0
msg_sess        db "Session: ", 0
msg_up          db "up", 0
msg_down        db "down", 0
msg_failed      db "FAILED (MAP or RECONNECT to revive)", 0
msg_lasterr     db "Last error: FN ", 0
msg_lasterr_op  db " op ", 0
msg_colon       db ": ", 0
msg_hidden      db "  hidden=", 0
msg_unloaded    db "FNDRIVE unloaded.", 0Dh, 0Ah, 0
msg_reconn      db "Reconnected.", 0Dh, 0Ah, 0
str_crlf        db 0Dh, 0Ah, 0

cfg_name1       db "FNDRIVE.CFG", 0
cfg_name2       db "\FNDRIVE\FNDRIVE.CFG", 0

tail_ptr        dw 0            ; command tail after the verb
tok_buf         times 16 db 0
line_work       times 128 db 0
cfg_buf         times 2048 db 0
key_buf         times 128 db 0
cfg_len         dw 0
cfg_keyfile     times 64 db 0
cfg_maps        times 40 db 0   ; 4 x {alias[9], letter}
cfg_map_count   db 0
status_buf      times 96 db 0
res_seg         dw 0
