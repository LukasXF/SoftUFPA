"""Folha de estilo servida em /estilo.css."""

CSS = r""":root{--fundo:#f4f5f7;--papel:#fff;--tinta:#1b2430;--suave:#667085;--linha:#e4e7ec;
--azul:#1f4e8c;--azul-escuro:#132f55;--verde:#067647;--vermelho:#b42318;--ambar:#93590a}
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;
background:var(--fundo);color:var(--tinta);display:flex;min-height:100vh}
h1{font-size:1.55rem;margin:0}h2{font-size:1.05rem;text-align:center;margin:1.4rem 0}
h3{font-size:.95rem;margin:0 0 .6rem}
a{color:var(--azul)}small{display:block;color:var(--suave);font-size:.8rem}
.nota{color:var(--suave);margin:.2rem 0 .8rem;font-size:.9rem}
aside{width:240px;flex:none;background:var(--azul-escuro);color:#fff;padding:20px 14px;
display:flex;flex-direction:column;gap:22px;position:sticky;top:0;height:100vh}
aside small{color:#aebfd8}
.marca{display:flex;gap:10px;align-items:center}.marca strong{font-size:1.25rem;letter-spacing:.04em}
.marca .brasao{width:30px}
nav{display:flex;flex-direction:column;gap:4px}
aside nav a{color:#dce5f3;text-decoration:none;padding:9px 12px;border-radius:8px}
aside nav a:hover,aside nav a.ativo{background:rgba(255,255,255,.13);color:#fff}
.quem{margin-top:auto;border-top:1px solid rgba(255,255,255,.15);padding-top:14px}
.quem a{color:#9ec5ff;font-size:.85rem}
.demo form{margin:0}
.demo button{width:100%;margin-top:6px;background:transparent;color:#dce5f3;border:1px dashed #7f97bb;
border-radius:8px;padding:8px;cursor:pointer;font:inherit;font-size:.8rem}
.demo button.ligada{background:var(--vermelho);border-color:#fda29b;color:#fff;font-weight:600}
main{flex:1;padding:28px 32px;min-width:0;max-width:1180px}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:18px;flex-wrap:wrap}
.acoes{display:flex;gap:8px;flex-wrap:wrap}
.cartao{background:var(--papel);border:1px solid var(--linha);border-radius:12px;padding:18px;margin-bottom:16px;
box-shadow:0 1px 2px rgba(16,24,40,.05)}
.botao{display:inline-block;background:var(--azul);color:#fff;border:1px solid var(--azul);border-radius:8px;
padding:8px 16px;font:inherit;font-weight:600;cursor:pointer;text-decoration:none}
.botao:hover{filter:brightness(1.1)}
.botao.secundario{background:#fff;color:var(--azul-escuro);border-color:#cfd6e0}
.botao.perigo{background:#fff;color:var(--vermelho);border-color:#fda29b}
input,select,textarea{font:inherit;color:inherit;border:1px solid #cfd6e0;border-radius:8px;padding:8px 10px;
background:#fff;width:100%}
:focus-visible{outline:3px solid #84b2ff;outline-offset:1px}
label{display:block;font-weight:600;font-size:.85rem;margin-bottom:12px}
label input,label textarea{font-weight:400;font-size:.95rem;margin-top:4px}
label.erro{color:var(--vermelho)}label.erro input{border-color:var(--vermelho);background:#fff4f3}
textarea{resize:vertical}
.aviso{padding:12px 16px;border-radius:10px;margin-bottom:16px;font-weight:600}
.aviso.ok{background:#ecfdf3;color:var(--verde);border:1px solid #abefc6}
.aviso.erro{background:#fef3f2;color:var(--vermelho);border:1px solid #fecdca}
.numeros{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.numero strong{font-size:1.9rem;display:block;color:var(--azul-escuro)}.numero span{color:var(--suave)}
.rolagem{overflow-x:auto;padding:4px 8px}
table{width:100%;border-collapse:collapse}
th{text-align:left;font-size:.75rem;text-transform:uppercase;letter-spacing:.05em;color:var(--suave)}
th,td{padding:11px 10px;border-bottom:1px solid var(--linha);vertical-align:top}
tr:last-child td{border-bottom:0}td a{font-weight:600;text-decoration:none;white-space:nowrap}
.selo{display:inline-block;padding:2px 10px;border-radius:99px;font-size:.78rem;font-weight:700;white-space:nowrap;
background:#eef0f3;color:#475467}
.s-em-revisao{background:#fef0c7;color:var(--ambar)}
.s-consolidado{background:#dcfae6;color:var(--verde)}
.s-publicado{background:#dbe8ff;color:var(--azul)}
.s-revogado,.s-falha-de-auditoria{background:#fee4e2;color:var(--vermelho)}
.modelos{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.modelos button,.perfis button{background:#fff;border:1px solid var(--linha);border-radius:14px;padding:22px 14px;
cursor:pointer;font:inherit;color:inherit;display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center}
.modelos button:hover,.perfis button:hover{border-color:var(--azul);box-shadow:0 6px 18px rgba(31,78,140,.14)}
.modelos .brasao{width:38px;color:var(--azul)}
.colunas{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:18px;align-items:start}
.colunas form textarea+button{margin-top:8px}.colunas section form input+button{margin-top:8px}
.folha{background:#fff;border:1px solid var(--linha);border-radius:4px;padding:42px 48px;margin-bottom:16px;
box-shadow:0 6px 24px rgba(16,24,40,.08)}
.folha .brasao{width:44px;display:block;margin:0 auto 8px;color:var(--azul-escuro)}
.orgao{text-align:center;font-weight:700;letter-spacing:.06em}
pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;margin:0}
details summary{cursor:pointer;color:var(--azul);font-weight:600}details .folha{padding:20px;margin:10px 0 0}
.comparar{display:flex;gap:6px;align-items:center;margin-bottom:12px}
.linha-tempo{list-style:none;margin:0;padding:0 0 0 14px;border-left:2px solid var(--linha)}
.linha-tempo li{margin-bottom:12px}
.diff div{white-space:pre-wrap;padding:2px 8px;font-family:Consolas,monospace;font-size:.87rem}
.diff i{display:inline-block;width:18px;font-style:normal;color:var(--suave)}
.diff .mais{background:#dcfae6;color:#054f31}.diff .menos{background:#fee4e2;color:#912018;text-decoration:line-through}
.busca{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.busca>input{flex:1 1 100%;font-size:1.05rem}.busca select{width:auto}
.busca label{margin:0;display:flex;gap:6px;align-items:center}.busca label input{width:auto;margin:0}
.vazio{padding:36px;text-align:center;color:var(--suave);border:2px dashed var(--linha);border-radius:12px;margin-bottom:16px}
.paginas{flex-direction:row}.paginas a{padding:6px 12px;border:1px solid var(--linha);border-radius:8px;background:#fff}
.paginas a.ativo{background:var(--azul);color:#fff}
.entrada{margin:auto;max-width:900px;text-align:center}
.grande{justify-content:center;margin-bottom:34px;color:var(--azul-escuro);text-align:left}
.grande .brasao{width:52px}.grande strong{font-size:1.9rem}
.perfis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:20px}
.avatar{width:46px;height:46px;border-radius:50%;background:var(--azul);color:#fff;display:grid;place-items:center;font-weight:700}
.perfis em{font-style:normal;font-size:.75rem;font-weight:700;color:var(--azul);text-transform:uppercase}
@media(max-width:900px){body{flex-direction:column}aside{width:100%;height:auto;position:static}
.colunas{grid-template-columns:1fr}.numeros,.modelos,.perfis{grid-template-columns:repeat(2,1fr)}main{padding:18px}}
@media print{aside,header,.aviso,.colunas>div+div{display:none}body{display:block;background:#fff}
.colunas{display:block}.folha{box-shadow:none;border:0}}
"""
