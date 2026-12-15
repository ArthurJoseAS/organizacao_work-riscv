#set page(paper: "a4")
#set par(justify: true)
#set text(font: "Liberation Serif", lang: "pt")
#set enum(numbering: "a.")

#set heading(numbering: "1.")
#show heading: set text(size: 14pt)
#show heading: set block(below: 1.2em)

#show outline: it => {
  show heading: set text(size: 18pt)
  it
}
#show outline.entry: set block(above: 1.2em)
#show title: set align(center)
#show outline: it => {
  show heading: set text(size: 18pt)
  it
}
#show outline.entry: set block(above: 1.2em)

#let ans(content) = {
  figure(block(stroke: 0.5pt, width: 100%, inset: 5pt)[
    #set align(left)
    #content
  ])
}

#let code(content) = {
  block(stroke: 0.5pt, width: 100%, inset: 5pt, breakable: true)[
    #set align(left)
    #content
  ]
}

#align(center, image("assets/ufrnlogo.png", width: 14%))

#align(center)[
  #text(size: 14pt)[
    Universidade Federal do Rio Grande do Norte
  ]
  #v(0.1em)
  #text(size: 14pt)[
    Departamento de Informática e Matemática Aplicada
  ]
]

#v(3em)

#title[Miniacelerador de rede neural integrado ao RISC-V]
#line(length: 100%)

#align(center)[
  #set text(size: 14pt)
  2026.2 - Unidade 3 \
  Organização de Computadores \
  DIM0129 \
]

#v(10em)

#align(center + horizon)[
  #set text(size: 14pt)
  Arthur Skeete \
  Vinicius de Lima
]

#align(center + bottom)[
  #datetime(year: 2026, month: 12, day: 15).display()
]


#set document(title: "Miniacelerador de rede neural integrado ao RISC-V")
#let claro = luma(94%)
#set page(
  paper: "a4",
  margin: (x: 23mm, y: 22mm),
  footer: text(size: 9pt)[
    DIM0129 - Organização de Computadores
    #h(1fr) #context counter(page).display()
  ],
)
#set text(lang: "pt", region: "BR", size: 11.5pt)
#set par(leading: 0.65em)
#let destaque(body) = block(
  width: 100%,
  inset: 11pt,
  fill: claro,
  radius: 3pt,
  body,
)


O projeto acrescenta ao processador RV32I monociclo um circuito que calcula
a saída de um neurônio artificial com duas entradas. O programa envia uma
entrada e seu peso por vez. Depois, lê o resultado em um registrador comum
do processador.

= Como o neurônio calcula a saída

Cada peso determina quanto uma entrada contribui para a soma. Dois
multiplicadores calculam essas contribuições em paralelo. O circuito soma
os produtos e só então aplica a *ReLU*: se a soma for negativa, a saída é
zero, caso contrário, a saída é a própria soma.

$ y = max(0, x_1 times w_1 + x_2 times w_2) $

#destaque[
  #grid(
    columns: (1fr, auto, 1fr, auto, 1fr),
    column-gutter: 8pt,
    align: center + horizon,
    [*Produtos em paralelo* \ $4 times 3 = 12$ \ $2 times 5 = 10$],
    [$arrow.r$],
    [*Soma* \ $12 + 10 = 22$],
    [$arrow.r$],
    [*ReLU* \ $max(0, 22) = 22$],
  )
]

== Por que somar em 32 bits?

As entradas e os pesos são inteiros de 8 bits com sinal, de $-128$ a $127$.
Cada produto cabe em 16 bits, mas a soma pode ultrapassar o limite positivo
de $32767$. Quando os quatro valores são $-128$, cada produto vale $16384$
e a soma chega a *32768*.

Em 16 bits com sinal, esse resultado seria interpretado como negativo e a
ReLU devolveria zero. Para evitar o erro, o circuito amplia cada produto
para 32 bits antes da soma, preservando o sinal. A saída também tem 32 bits
com sinal, a largura dos registradores do RV32I.

== Como os valores chegam ao circuito

O módulo `NeuronAccelerator` é combinacional: a saída acompanha os valores
das entradas, sem esperar um pulso de relógio. Já o `NeuronAcceleratorUnit`
guarda os dois pares entre instruções. Assim, o processador usa as duas
leituras do banco de registradores existente para enviar um par por vez.

Essa escolha mantém a interface simples, mas exige duas instruções para
enviar os dados. O paralelismo está no cálculo: os dois produtos ficam
prontos juntos. Como a soma e a ReLU ainda precisam terminar antes da
escrita no registrador, o tempo dessas operações pode limitar a frequência
do processador. A simulação funcional verifica os resultados, mas não
mede essa frequência.

#figure(
  block(width: 460pt, height: 148pt)[
    #set text(size: 10pt, fill: black)
    #set par(justify: false, leading: 0.3em)
    #let at(x, y, body) = place(top + left, dx: x * 1pt, dy: y * 1pt, body)
    #let bloco(x, y, w, h, body, fill: white) = at(x, y, rect(
      width: w * 1pt,
      height: h * 1pt,
      radius: 3pt,
      inset: 2pt,
      stroke: 0.7pt + black,
      fill: fill,
      align(center + horizon, body),
    ))
    #let fio(x, y, dx, dy, controle: false) = {
      let estilo = if controle {
        (dash: "dashed", paint: black, thickness: 0.8pt)
      } else { 0.9pt + black }
      at(x, y, line(end: (dx * 1pt, dy * 1pt), stroke: estilo))
    }
    #let seta(x, y, angulo: 0deg) = at(x, y, rotate(
      angulo,
      origin: top + left,
      polygon(fill: black, (0pt, 0pt), (-5pt, -2.5pt), (-5pt, 2.5pt)),
    ))

    #bloco(0, 2, 90, 22, [*Controle*], fill: claro)
    #bloco(0, 63, 90, 40, [*Banco de* \ *registradores*], fill: claro)
    #bloco(118, 35, 250, 90, [], fill: claro)
    #at(118, 39, box(width: 250pt, align(center)[*Miniacelerador*]))
    #bloco(127, 55, 60, 56, [Pares \ $(x_1, w_1)$ \ $(x_2, w_2)$])
    #bloco(203, 55, 46, 23, [$x_1 times w_1$])
    #bloco(203, 88, 46, 23, [$x_2 times w_2$])
    #bloco(266, 70, 38, 26, [Soma])
    #bloco(320, 70, 39, 26, [ReLU])
    #bloco(387, 63, 73, 40, [*Seletor de* \ *escrita*], fill: claro)

    // Controle da carga dos pares e da seleção do resultado.
    #for (x, y, inicio, nome) in (
      (157, 55, 19, "acc_load"),
      (423, 63, 6, "acc_exec"),
    ) {
      fio(90, inicio, x - 90, 0, controle: true)
      fio(x, inicio, 0, y - inicio, controle: true)
      seta(x, y, angulo: 90deg)
      at(x - 56, inicio + 3, raw(nome))
    }
    #at(95, 65, [`rs1`])
    #at(95, 88, [`rs2`])
    #for (x, fim) in ((90, 127), (304, 320), (359, 387)) {
      fio(x, 83, fim - x, 0)
      seta(fim, 83)
    }
    #for (y, destino) in ((66, 77), (100, 89)) {
      fio(187, y, 16, 0)
      seta(203, y)
      fio(249, y, 8, 0)
      fio(257, y, 0, destino - y)
      fio(257, destino, 9, 0)
      seta(266, destino)
    }
    #fio(423, 103, 0, 38)
    #fio(423, 141, -378, 0)
    #fio(45, 141, 0, -38)
    #seta(45, 103, angulo: -90deg)
    #at(161, 133, box(fill: white, inset: (
      x: 5pt,
      y: 3pt,
    ))[Resultado de 32 bits em `rd`])
  ],
  kind: image,
  caption: [Integração ao RV32I. As linhas tracejadas indicam sinais de controle.],
) <arquitetura-rv32i>

#pagebreak()

= Como usar o acelerador

O processador reconhece duas novas instruções no espaço `OP_CUSTOM_0`,
que já abriga `max`, `mac` e `sign`. Com os operandos nos registradores,
um cálculo exige *três instruções, ou três ciclos* neste processador:

+ `acc_load rs1, rs2` guarda a primeira entrada e seu peso.
+ `acc_load rs1, rs2` guarda a segunda entrada e seu peso.
+ `acc_exec rd` grava a saída no registrador de destino e prepara a próxima
  carga para o primeiro par.

Cada carga usa apenas os 8 bits menos significativos de cada registrador,
com sinal. *Envie os dois pares a cada cálculo:* `acc_exec` não apaga os
valores anteriores. Se o programa enviar só um par, o outro pode vir do
cálculo anterior.

== Exemplo: gravar 22 na memória

O primeiro caso de `acc_test.s` usa a diretiva `.insn` para codificar as
instruções personalizadas. Os comentários indicam a operação equivalente.

#destaque[
  ```
  addi x1, x0, 4
  addi x2, x0, 3
  .insn r 0b0001011, 4, 0, x0, x1, x2    # acc_load x1, x2
  addi x3, x0, 2
  addi x4, x0, 5
  .insn r 0b0001011, 4, 0, x0, x3, x4    # acc_load x3, x4
  .insn r 0b0001011, 5, 0, x10, x0, x0   # acc_exec x10
  sw x10, 0(x0)                          # memória[0] = 22
  ```
]

A instrução `sw` já pode usar `x10` logo após `acc_exec`. Contando as
quatro instruções que preparam os valores e a escrita na memória, o
exemplo completo leva oito ciclos.

= Resultados da simulação

No ModelSim, o circuito passou nos 10 casos de cálculo e a interface passou
nas 49 verificações de carga, retenção e reinicialização. O programa
integrado terminou em 37 ciclos. Os cinco valores gravados na memória
coincidiram com os esperados.

#table(
  columns: (1fr, auto, auto, auto),
  align: (left, right, right, right),
  stroke: (x: none, y: 0.5pt + luma(78%)),
  fill: (_, y) => if y == 0 { claro },
  inset: (x: 7pt, y: 4pt),
  table.header([*Pares (entrada, peso)*], [*Soma*], [*Esperado*], [*Obtido*]),
  [$(4, 3)$ e $(2, 5)$], [22], [22], [22],
  [$(5, -4)$ e $(3, 2)$], [$-14$], [0], [0],
  [$(-6, -5)$ e $(4, -2)$], [22], [22], [22],
  [$(-128, -128)$ e $(-128, -128)$], [32768], [32768], [32768],
  [$(0, 127)$ e $(-128, 0)$], [0], [0], [0],
)

== Forma de onda da unidade combinacional

Para os testes realizados a forma de onda para o unidade aceleradora
combinacional foi a seguinte:

#figure(
  kind: image,
  caption: [Testes da unidade aceleradora combinacional],
  image("assets/wave_neuron_accelerator.png"),
)

== Forma de onda da integração

Já a forma de onda com a unidade integrada ao processador foi a seguinte:

#figure(
  kind: image,
  caption: [Testes de integração],
  image("assets/wave_neuron_accelerator_unit.png"),
)
