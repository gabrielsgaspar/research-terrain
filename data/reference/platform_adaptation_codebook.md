# Codebook: what a mayoral platform promises about climate risk

Decision 0018, idea 0020. The classes were decided by the planner under
Gabriel's delegation of 2026-12-03; this codebook is approved by merging it.
The measure it feeds is model-only: no person has labelled a text yet
(decision 0018, point 7, is pending).
It is the only instruction a labelling model receives, with the texts; its
SHA-256 is stored in `data/reference/platform_adaptation_labels.yaml`.
Changing a word of it means relabelling.

## The task

Each text is one segment (one or two sentences) of a mayoral candidate's
government platform (proposta de governo), filed with the electoral court in
2020 or 2024. Identity numbers are replaced by `[ID]` and e-mail addresses by
`[EMAIL]`. For each text, give **one class** (below).

Judge only the text. Do not guess the town, the candidate, the party or
what happened there. A segment about any town, in any state, is judged the
same way.

## Classes

| Class | What it covers |
| --- | --- |
| `ADAPT_SPECIFIC` | A concrete measure against floods, landslides, storms or drought: storm-water drainage, slope containment, early warning, Defesa Civil, water security, relocation from risk areas, risk mapping and risk plans. |
| `ADAPT_GENERIC` | Climate risk or adaptation named without a concrete measure: "enfrentar as mudanças climáticas", "cidade resiliente", "prevenir desastres", "adaptação climática". |
| `RELIEF` | Relief and reconstruction after a disaster: aid to victims, the homeless or the displaced, rebuilding what a flood, landslide, storm or drought destroyed, emergency support. |
| `ENV_OTHER` | Environment that is not about climate risk: waste, recycling, sewage, water treatment and supply networks, parks and green areas, trees, environmental education and licensing, animal welfare, renewable energy, emissions. |
| `NONE` | Everything else: health, education, roads, jobs, culture, administration, and any text with no promise. |

### Words that point to each class

- `ADAPT_SPECIFIC`:
  - Storm-water works on their own: MACRODRENAGEM, GALERIAS PLUVIAIS,
    DRENAGEM PLUVIAL, PISCINÕES, BACIAS DE CONTENÇÃO, DETENÇÃO or RETENÇÃO,
    CANALIZAÇÃO DE CÓRREGOS, DIQUES, COMPORTAS, CONTENÇÃO DE CHEIAS.
  - Any drainage or river work framed against ENCHENTES, ALAGAMENTOS,
    INUNDAÇÕES, CHUVAS, DESLIZAMENTOS or ÁREAS DE RISCO: DRENAGEM,
    MICRODRENAGEM, BOCAS DE LOBO, CANAIS, DESASSOREAMENTO, LIMPEZA DE RIOS,
    CÓRREGOS and CANAIS.
  - Slopes: CONTENÇÃO DE ENCOSTAS, MUROS DE ARRIMO, OBRAS DE CONTENÇÃO,
    ESTABILIZAÇÃO DE TALUDES, DESLIZAMENTOS, ÁREAS DE RISCO (with a measure).
  - Warning and civil defence: DEFESA CIVIL (structure, staff, equipment,
    plans), SISTEMA DE ALERTA, ALERTA POR SMS, SIRENES, MONITORAMENTO DE
    CHUVAS, PLUVIÔMETROS, NUPDEC, PLANO DE CONTINGÊNCIA.
  - Risk planning: MAPEAMENTO DE ÁREAS DE RISCO, PLANO MUNICIPAL DE REDUÇÃO
    DE RISCOS, CARTA GEOTÉCNICA, PLANO DE ADAPTAÇÃO with named actions.
  - Water security (scarcity and drought): CISTERNAS, POÇOS ARTESIANOS,
    BARRAGENS, AÇUDES, BARREIROS, ADUTORAS, RESERVATÓRIOS, CAPTAÇÃO DE ÁGUA
    DA CHUVA, DESSALINIZADORES, CARRO-PIPA / CAMINHÃO-PIPA (against drought),
    CONVIVÊNCIA COM O SEMIÁRIDO, SECA, ESTIAGEM, CRISE HÍDRICA (with a
    measure).
  - Relocation: REASSENTAMENTO, REMOÇÃO or REALOCAÇÃO DE FAMÍLIAS DE ÁREAS
    DE RISCO, HABITAÇÃO for families in risk areas.
- `ADAPT_GENERIC`: MUDANÇAS CLIMÁTICAS, CRISE CLIMÁTICA, EVENTOS EXTREMOS,
  RESILIÊNCIA, CIDADE RESILIENTE, ADAPTAÇÃO, PREVENÇÃO DE DESASTRES, GESTÃO
  DE RISCOS, when no concrete measure from the list above is named.
- `RELIEF`: VÍTIMAS, DESABRIGADOS, DESALOJADOS, AFETADOS PELAS ENCHENTES /
  PELA SECA, AUXÍLIO, ALUGUEL SOCIAL for those affected, CESTAS BÁSICAS for
  those affected, RECONSTRUÇÃO, RECUPERAÇÃO of what was destroyed or damaged,
  ESTADO DE CALAMIDADE, SITUAÇÃO DE EMERGÊNCIA, ATENDIMENTO EMERGENCIAL.
- `ENV_OTHER`: MEIO AMBIENTE, COLETA SELETIVA, RECICLAGEM, RESÍDUOS SÓLIDOS,
  ATERRO SANITÁRIO, LIXÕES, ESGOTAMENTO SANITÁRIO, SANEAMENTO BÁSICO,
  TRATAMENTO DE ÁGUA, REDE DE ABASTECIMENTO (extending or improving the
  network), ARBORIZAÇÃO, REFLORESTAMENTO, MATA CILIAR, NASCENTES, PARQUES,
  ÁREAS VERDES, EDUCAÇÃO AMBIENTAL, LICENCIAMENTO AMBIENTAL, FISCALIZAÇÃO
  AMBIENTAL, BEM-ESTAR ANIMAL, CASTRAÇÃO, ENERGIA SOLAR, ENERGIA RENOVÁVEL,
  CARBONO, EMISSÕES.

## Decision rules and borderline cases

1. **Priority.** If a segment holds more than one class, give the first of
   this order that applies: `ADAPT_SPECIFIC`, `RELIEF`, `ADAPT_GENERIC`,
   `ENV_OTHER`, `NONE`. A segment that promises a health post and drainage
   is `ADAPT_SPECIFIC`.
2. **A measure, not a word.** `ADAPT_SPECIFIC` needs a concrete measure from
   its list (a work, a system, a body, a plan with named actions, a
   relocation). Naming the risk alone ("o município sofre com enchentes")
   is `ADAPT_GENERIC` if it promises to act, `NONE` if it only describes.
3. **Drainage counts only against floods and rain, or as storm-water works
   on their own.** Drainage framed against floods, flooding, rain,
   landslides or risk areas ("drenagem para acabar com os alagamentos do
   bairro") is `ADAPT_SPECIFIC`, and so are storm-water works named on their
   own (galerias pluviais, macrodrenagem, bacias de contenção). Routine
   drainage with paving and no such framing ("pavimentação e drenagem das
   ruas do bairro") is `NONE`: ordinary infrastructure. Paving alone is
   `NONE`.
4. **Water: sources and storage are adaptation; networks are not.** New
   sources or storage (wells, cisterns, dams, reservoirs, adutoras, rain
   capture) or anything named against drought or scarcity is
   `ADAPT_SPECIFIC`. Extending, improving or treating the supply network
   ("ampliar a rede de abastecimento de água", "água tratada para todos")
   with no word of scarcity is `ENV_OTHER`.
5. **Reconstruction needs a disaster.** Rebuilding or recovering something
   the text says a flood, landslide, storm, drought or emergency damaged is
   `RELIEF`. Ordinary repairs ("recuperar as estradas vicinais") are `NONE`.
   Rebuilding with protection ("reconstruir a ponte com nova drenagem") is
   `ADAPT_SPECIFIC` (rule 1).
6. **Defesa Civil is always specific**, whatever the promise about it
   (create, structure, equip, train). Generic safety (guarda municipal,
   segurança pública, iluminação) is `NONE`.
7. **Housing.** New housing for families removed from risk areas is
   `ADAPT_SPECIFIC`; for families made homeless by a disaster, `RELIEF`;
   housing programmes in general, `NONE`.
8. **Trees and forests** are `ENV_OTHER`, unless the text names them against
   floods, landslides or erosion of slopes ("reflorestar as encostas para
   evitar deslizamentos" is `ADAPT_SPECIFIC`).
9. **Headings, slogans and lists of themes** ("Meio ambiente e
   sustentabilidade", "Eixo 4: Cidade sustentável") take the class of what
   they name, by the rules above; a heading with no topic is `NONE`.
10. **When unsure between two classes**, choose the later one in the order of
    rule 1 (the less specific).

## Output

One line per text, in the order given: the text's number and its class,
separated by a tab. Nothing else.
