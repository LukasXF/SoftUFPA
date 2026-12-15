# Como publicar o SGDO (Supabase + Vercel)

Tempo estimado: 30 a 40 minutos. Se algo travar, use a versão local (`iniciar.bat`).
**Não envie senhas nem o endereço do banco a ninguém**, e não os escreva em arquivos do repositório.

## 1. Código no GitHub

O repositório `LukasXF/SoftUFPA` precisa ter, **na raiz**, as pastas `sgdo/`, `docs/`, `tests/` e os
arquivos `index.py`, `requirements.txt` etc. Se ainda estiverem dentro de uma subpasta, mova-os.

## 2. Banco no Supabase

1. Em supabase.com, crie um projeto (plano gratuito). Dê um nome, escolha uma **senha só com letras e números**
   (anote-a) e a região **South America (São Paulo)**.
2. Espere o projeto terminar de ser criado.
3. Clique em **Connect** (topo da página), procure **Transaction pooler** e copie o endereço (URI).
   Ele é parecido com `postgresql://postgres.xxxx:[YOUR-PASSWORD]@aws-0-...pooler.supabase.com:6543/postgres`.
4. Troque `[YOUR-PASSWORD]` pela senha, sem os colchetes.

Use o **Transaction pooler** (porta 6543). O endereço de conexão direta só funciona por IPv6, que a Vercel não usa.
Não precisa criar tabelas: o sistema cria tudo sozinho na primeira vez.

## 3. Publicação na Vercel

1. Em vercel.com, entre com o GitHub e clique em **Add New → Project**, escolhendo o repositório `SoftUFPA`.
2. Em **Framework Preset**, deixe **Other**. Não altere os comandos de build.
3. Abra **Environment Variables** e crie `DATABASE_URL` com o endereço do passo 2.4.
4. Clique em **Deploy**. Ao terminar, abra o endereço que a Vercel mostrar.

Na primeira abertura o sistema cria as tabelas e os documentos de exemplo (pode levar alguns segundos).

## 4. Conferir

- A tela "Quem está acessando?" aparece com os 4 integrantes.
- Entre como **Lukas** e crie uma Portaria. Se o documento for salvo, o banco está funcionando.
- Para recomeçar a demonstração: abra o endereço do site seguido de `/demo` e use **Restaurar exemplos**.

## Se der erro

| O que aparece | O que fazer |
|---|---|
| "Falta configurar a variável DATABASE_URL" | Crie a variável (passo 3.3) e faça um **Redeploy**. |
| Erro de senha ou "authentication failed" | Confira a senha no endereço; se tiver símbolos, redefina-a no Supabase (**Project Settings → Database**) com letras e números. |
| Erro de conexão ou "network unreachable" | Você copiou o endereço direto. Use o **Transaction pooler** (passo 2.3). |
| Página 404 ou tela em branco | Confira se `index.py` e a pasta `sgdo/` estão na raiz do repositório. Abra `/saude`: deve mostrar `ok`. |

## Antes de apresentar

- Abra o link alguns minutos antes: a primeira requisição depois de um tempo parado é mais lenta.
- Se o projeto do Supabase tiver sido pausado por inatividade, restaure-o no painel do Supabase.
- Deixe a versão local pronta (`iniciar.bat`) como plano B.
