; 7400sCCP16 仕様案。X と Y はそれぞれ H, L に 0..15 を設定する。
; 既定は FFh × FFh。部分積は既存の 4 bit 乗算器で求める。
.equ XH 15
.equ XL 15
.equ YH 15
.equ YL 15
.equ CROSS 0
.equ LOW 1
.equ PRODUCT 2
.equ REST 3
.equ TEN_K 4
.equ ONE_K 5
.equ DIGIT 6
.equ PAIR 7

        LDI XH
        MULI YL
        ST CROSS
        LDI XL
        MULI YH
        ADD CROSS
        ST CROSS
        LDI XL
        MULI YL
        ST LOW
        LDI XH
        MULI YH
        SHL
        SHL
        SHL
        SHL
        ADD CROSS
        SHL
        SHL
        SHL
        SHL
        ADD LOW
        ST PRODUCT
        ST REST

; 10000 = 0x2710、1000 = 0x03E8。即値は 8 bit のまま。
        LDI 0x27
        SHL
        SHL
        SHL
        SHL
        SHL
        SHL
        SHL
        SHL
        ORI 0x10
        ST TEN_K
        LDI 0x03
        SHL
        SHL
        SHL
        SHL
        SHL
        SHL
        SHL
        SHL
        ORI 0xE8
        ST ONE_K

; 万・千・百・十の順に引けた回数を数え、残りを一の位とする。
        CLR
        OUT 3
        ST DIGIT
m_loop: LD REST
        CMP TEN_K
        JNC m_end
        SUB TEN_K
        ST REST
        LD DIGIT
        INC
        ST DIGIT
        JMP m_loop
m_end:  LD DIGIT
        OUT 2
        CLR
        ST DIGIT
k_loop: LD REST
        CMP ONE_K
        JNC k_end
        SUB ONE_K
        ST REST
        LD DIGIT
        INC
        ST DIGIT
        JMP k_loop
k_end:  LD DIGIT
        SHL
        SHL
        SHL
        SHL
        ST PAIR
        CLR
        ST DIGIT
h_loop: LD REST
        CMPI 100
        JNC h_end
        SUBI 100
        ST REST
        LD DIGIT
        INC
        ST DIGIT
        JMP h_loop
h_end:  LD DIGIT
        OR PAIR
        OUT 1
        CLR
        ST DIGIT
t_loop: LD REST
        CMPI 10
        JNC t_end
        SUBI 10
        ST REST
        LD DIGIT
        INC
        ST DIGIT
        JMP t_loop
t_end:  LD DIGIT
        SHL
        SHL
        SHL
        SHL
        OR REST
        OUT 0
        LD PRODUCT
        HLT
