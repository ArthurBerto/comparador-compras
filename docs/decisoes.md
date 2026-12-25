# Decisões

Registro curto do que foi escolhido e por quê.

## 1. Streamlit no Community Cloud

Permite fazer a interface só com Python e publicar de graça a cada merge.
**Custo:** o app dorme após 12 horas sem uso, e o plano gratuito limita os apps
privados.

## 2. PostgreSQL no Neon

O banco gratuito dorme quando ocioso e acorda sozinho na próxima conexão.

## 3. Repositório público, dados privados

Serve de portfólio e permite proteger a `main` de graça. Nenhum dado de compra
entra no Git: `.gitignore` bloqueia arquivos de nota, e o CI procura segredos,
CPF e chaves de acesso.
**Custo:** o CI só avisa depois do push. Um dado exposto deve ser considerado
vazado, mesmo que o commit seja apagado.

## 4. Ruff e pytest

O Ruff faz lint e formatação em uma só ferramenta. O pytest é o padrão em Python.

## 5. Versões fixadas

Dependências diretas têm versão exata, e as actions são fixadas pelo hash do
commit, porque uma tag pode ser alterada pelo autor.
**Custo:** as atualizações são manuais.

## 6. HTML antes de URL e PDF

A consulta pelo QR Code pode exigir captcha, que não será contornado. O HTML
salvo pelo usuário não depende disso, então é implementado primeiro.

## 7. Migrações com Alembic, aplicadas manualmente

A estrutura do banco é versionada junto com o código. A migração roda pelo
workflow **Migrar banco**, e não ao abrir o app nem a cada merge, para que alterar
o banco real seja sempre um ato consciente.
**Custo:** é preciso lembrar de rodá-lo; o app avisa se as tabelas não existirem.

## 8. Regras garantidas pelo banco

Nota duplicada, quantidade zero e valores negativos são recusados por restrições
do PostgreSQL. Assim, a regra vale mesmo se houver um erro no código do app.

## 9. Testes em PostgreSQL de verdade

SQLite seria mais simples, mas não tem os mesmos tipos e restrições. O CI sobe um
PostgreSQL descartável. Os testes usam `TEST_DATABASE_URL`, uma variável separada,
para não apagar o banco real por engano.

## 10. CNPJ e chave de acesso aceitam letras

Desde julho de 2026, novos CNPJs podem ter letras nas 12 primeiras posições, e
elas também aparecem na chave de acesso da nota.
