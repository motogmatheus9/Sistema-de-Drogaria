import os

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector
from mysql.connector import Error

load_dotenv()

app = Flask(__name__)
# Necessária para usar flash(). Defina SECRET_KEY no .env (e na hospedagem)
app.secret_key = os.getenv('SECRET_KEY', 'troque-esta-chave-em-producao')


# ==========================================
# CONEXÃO COM O BANCO (dados vêm do .env)
# ==========================================
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        database=os.getenv('DB_NAME')
    )


def conectar():
    """Igual ao get_db_connection, mas devolve None em caso de erro."""
    try:
        return get_db_connection()
    except Error as e:
        print("Erro ao conectar ao banco:", e)
        return None


# ==========================================
# 1. DASHBOARD
# ==========================================
@app.route("/")
def home():
    total_medicamentos = 0
    total_clientes = 0
    total_estoque = 0
    vendas_hoje = 0.0
    vendas_mes = 0.0
    estoque_baixo = 0
    ultimas_vendas = []

    conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)

            cursor.execute("SELECT COUNT(*) AS total FROM produtos")
            total_medicamentos = cursor.fetchone()['total']

            cursor.execute("SELECT COUNT(*) AS total FROM clientes")
            total_clientes = cursor.fetchone()['total']

            cursor.execute("SELECT COALESCE(SUM(quantidade_atual), 0) AS total FROM lotes")
            total_estoque = cursor.fetchone()['total']

            cursor.execute(
                "SELECT COALESCE(SUM(total), 0) AS total FROM vendas "
                "WHERE DATE(data_venda) = CURDATE() AND status = 'FINALIZADA'"
            )
            vendas_hoje = float(cursor.fetchone()['total'])

            cursor.execute(
                "SELECT COALESCE(SUM(total), 0) AS total FROM vendas "
                "WHERE MONTH(data_venda) = MONTH(CURDATE()) "
                "AND YEAR(data_venda) = YEAR(CURDATE()) AND status = 'FINALIZADA'"
            )
            vendas_mes = float(cursor.fetchone()['total'])

            cursor.execute("SELECT COUNT(*) AS total FROM lotes WHERE quantidade_atual <= 10")
            estoque_baixo = cursor.fetchone()['total']

            cursor.execute("""
                SELECT v.id_venda, v.data_venda,
                       COALESCE(c.nome, 'Cliente Avulso') AS cliente, v.total
                FROM vendas v
                LEFT JOIN clientes c ON v.id_cliente = c.id_cliente
                ORDER BY v.id_venda DESC LIMIT 5
            """)
            ultimas_vendas = cursor.fetchall()

            cursor.close()
        except Error as e:
            print(f"Erro no banco (dashboard): {e}")
            flash("Não foi possível carregar todos os dados do dashboard.", "erro")
        finally:
            conexao.close()
    else:
        flash("Não foi possível conectar ao banco de dados.", "erro")

    return render_template(
        "index.html",
        total_medicamentos=total_medicamentos,
        total_clientes=total_clientes,
        total_estoque=total_estoque,
        vendas_hoje=vendas_hoje,
        vendas_mes=vendas_mes,
        estoque_baixo=estoque_baixo,
        ultimas_vendas=ultimas_vendas
    )


# nomes alternativos que os templates podem usar em url_for(...)
app.add_url_rule("/dashboard", endpoint="dashboard", view_func=home)
app.add_url_rule("/inicio", endpoint="index", view_func=home)


# ==========================================
# 2. CLIENTES
# ==========================================
@app.route("/clientes")
def listar_clientes():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM clientes ORDER BY id_cliente DESC")
        clientes = cursor.fetchall()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Erro ao buscar clientes: {e}")
        flash("Erro ao buscar clientes.", "erro")
        clientes = []

    return render_template("clientes.html", clientes=clientes, cliente_edit=None)


# nome antigo da rota, caso algum template ainda use url_for('clientes')
app.add_url_rule("/clientes/lista", endpoint="clientes", view_func=listar_clientes)


@app.route("/clientes/cadastrar", methods=["POST"])
def cadastrar_cliente():
    nome = request.form.get("nome", "").strip()
    cpf = request.form.get("cpf", "").strip()
    telefone = request.form.get("telefone", "").strip()
    email = request.form.get("email", "").strip()

    if not nome:
        flash("O nome do cliente é obrigatório.", "erro")
        return redirect(url_for("listar_clientes"))

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "INSERT INTO clientes (nome, cpf, telefone, email) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (nome, cpf, telefone, email))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Cliente cadastrado com sucesso!", "sucesso")
    except Exception as e:
        print(f"Erro ao cadastrar cliente: {e}")
        flash("Erro ao cadastrar cliente. Verifique se o CPF já existe.", "erro")

    return redirect(url_for("listar_clientes"))


@app.route("/clientes/editar/<int:id_cliente>")
def editar_cliente(id_cliente):
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM clientes ORDER BY id_cliente DESC")
        clientes = cursor.fetchall()

        cursor.execute("SELECT * FROM clientes WHERE id_cliente = %s", (id_cliente,))
        cliente_edit = cursor.fetchone()

        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Erro ao carregar cliente: {e}")
        flash("Erro ao carregar cliente.", "erro")
        clientes, cliente_edit = [], None

    if cliente_edit is None:
        flash("Cliente não encontrado.", "erro")
        return redirect(url_for("listar_clientes"))

    return render_template("clientes.html", clientes=clientes, cliente_edit=cliente_edit)


@app.route("/clientes/atualizar/<int:id_cliente>", methods=["POST"])
def atualizar_cliente(id_cliente):
    nome = request.form.get("nome", "").strip()
    cpf = request.form.get("cpf", "").strip()
    telefone = request.form.get("telefone", "").strip()
    email = request.form.get("email", "").strip()

    if not nome:
        flash("O nome do cliente é obrigatório.", "erro")
        return redirect(url_for("editar_cliente", id_cliente=id_cliente))

    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "UPDATE clientes SET nome = %s, cpf = %s, telefone = %s, email = %s WHERE id_cliente = %s"
        cursor.execute(sql, (nome, cpf, telefone, email, id_cliente))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Cliente atualizado com sucesso!", "sucesso")
    except Exception as e:
        print(f"Erro ao atualizar cliente: {e}")
        flash("Erro ao atualizar cliente.", "erro")

    return redirect(url_for("listar_clientes"))


@app.route("/clientes/excluir/<int:id_cliente>", methods=["POST"])
def excluir_cliente(id_cliente):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM clientes WHERE id_cliente = %s", (id_cliente,))
        conn.commit()
        cursor.close()
        conn.close()
        flash("Cliente excluído com sucesso!", "sucesso")
    except Exception as e:
        # Falha comum: cliente já tem vendas ligadas a ele (chave estrangeira)
        print(f"Erro ao excluir cliente: {e}")
        flash("Não foi possível excluir. O cliente pode ter vendas registradas.", "erro")

    return redirect(url_for("listar_clientes"))


# ==========================================
# 3. MEDICAMENTOS / PRODUTOS
# ==========================================
@app.route("/medicamentos")
def medicamentos():
    produtos = []
    conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("""
                SELECT p.id_produto, p.nome, c.nome AS categoria,
                       p.preco_custo, p.preco_venda, p.ativo
                FROM produtos p
                LEFT JOIN categorias c ON p.id_categoria = c.id_categoria
                ORDER BY p.nome ASC
            """)
            produtos = cursor.fetchall()
            cursor.close()
        except Error as e:
            print("Erro ao carregar medicamentos:", e)
            flash("Erro ao carregar medicamentos.", "danger")
        finally:
            conexao.close()

    return render_template("medicamentos.html", produtos=produtos)


@app.route("/medicamentos/novo", methods=["GET", "POST"])
@app.route("/cadastrar_medicamento", methods=["GET", "POST"])
def cadastrar_medicamento():
    conexao = conectar()

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        id_categoria = request.form.get("id_categoria") or None
        preco_custo = request.form.get("preco_custo", 0.0)
        preco_venda = request.form.get("preco_venda", 0.0)

        if not nome:
            flash("O nome do medicamento é obrigatório.", "danger")
        elif conexao:
            try:
                cursor = conexao.cursor()
                cursor.execute(
                    "INSERT INTO produtos (nome, id_categoria, preco_custo, preco_venda, ativo) "
                    "VALUES (%s, %s, %s, %s, TRUE)",
                    (nome, id_categoria, preco_custo, preco_venda)
                )
                conexao.commit()
                cursor.close()
                flash("Medicamento cadastrado com sucesso!", "success")
                return redirect(url_for("medicamentos"))
            except Error as e:
                conexao.rollback()
                flash(f"Erro ao cadastrar medicamento: {e}", "danger")
            finally:
                conexao.close()
                conexao = None

    categorias = []
    if conexao is None:
        conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("SELECT id_categoria, nome FROM categorias ORDER BY nome ASC")
            categorias = cursor.fetchall()
            cursor.close()
        except Error as e:
            print("Erro ao carregar categorias:", e)
        finally:
            conexao.close()

    return render_template("cadastrar_medicamento.html", categorias=categorias)


# nome alternativo usado em alguns templates
app.add_url_rule("/cadastrar_medicamentos", endpoint="cadastrar_medicamentos",
                 view_func=cadastrar_medicamento, methods=["GET", "POST"])


@app.route("/medicamentos/editar/<int:id_produto>", methods=["GET", "POST"])
@app.route("/editar_medicamento/<int:id_produto>", methods=["GET", "POST"])
def editar_medicamento(id_produto):
    conexao = conectar()

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        id_categoria = request.form.get("id_categoria") or None
        preco_custo = request.form.get("preco_custo", 0.0)
        preco_venda = request.form.get("preco_venda", 0.0)
        ativo = 1 if request.form.get("ativo") else 0

        if conexao:
            try:
                cursor = conexao.cursor()
                cursor.execute(
                    "UPDATE produtos SET nome = %s, id_categoria = %s, preco_custo = %s, "
                    "preco_venda = %s, ativo = %s WHERE id_produto = %s",
                    (nome, id_categoria, preco_custo, preco_venda, ativo, id_produto)
                )
                conexao.commit()
                cursor.close()
                flash("Medicamento atualizado com sucesso!", "success")
                return redirect(url_for("medicamentos"))
            except Error as e:
                conexao.rollback()
                flash(f"Erro ao atualizar medicamento: {e}", "danger")
            finally:
                conexao.close()
                conexao = None

    produto = None
    categorias = []
    if conexao is None:
        conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("SELECT * FROM produtos WHERE id_produto = %s", (id_produto,))
            produto = cursor.fetchone()
            cursor.execute("SELECT id_categoria, nome FROM categorias ORDER BY nome ASC")
            categorias = cursor.fetchall()
            cursor.close()
        except Error as e:
            print("Erro ao buscar medicamento:", e)
        finally:
            conexao.close()

    if not produto:
        flash("Medicamento não encontrado.", "danger")
        return redirect(url_for("medicamentos"))

    return render_template("editar_medicamento.html", produto=produto, categorias=categorias)


# ==========================================
# 4. CATEGORIAS
# ==========================================
@app.route("/categorias", methods=["GET", "POST"])
def categorias():
    conexao = conectar()

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        descricao = request.form.get("descricao")

        if not nome:
            flash("O nome da categoria é obrigatório.", "danger")
        elif conexao:
            try:
                cursor = conexao.cursor()
                cursor.execute(
                    "INSERT INTO categorias (nome, descricao) VALUES (%s, %s)",
                    (nome, descricao)
                )
                conexao.commit()
                cursor.close()
                flash("Categoria cadastrada com sucesso!", "success")
                return redirect(url_for("categorias"))
            except Error as e:
                conexao.rollback()
                flash(f"Erro ao cadastrar categoria: {e}", "danger")
            finally:
                conexao.close()
                conexao = None

    lista_categorias = []
    if conexao is None:
        conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("SELECT * FROM categorias ORDER BY nome ASC")
            lista_categorias = cursor.fetchall()
            cursor.close()
        except Error as e:
            print("Erro ao carregar categorias:", e)
        finally:
            conexao.close()

    return render_template("categorias.html", categorias=lista_categorias)


# ==========================================
# 5. ESTOQUE (saldo, entrada e saída)
# ==========================================
@app.route("/estoque")
def estoque():
    produtos_estoque = []
    conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("""
                SELECT p.id_produto,
                       p.nome,
                       p.nome AS produto,
                       c.nome AS categoria,
                       COALESCE(SUM(l.quantidade_atual), 0) AS total_estoque,
                       COALESCE(SUM(l.quantidade_atual), 0) AS estoque,
                       p.preco_venda
                FROM produtos p
                LEFT JOIN categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN lotes l ON p.id_produto = l.id_produto
                WHERE p.ativo = TRUE
                GROUP BY p.id_produto, p.nome, c.nome, p.preco_venda
                ORDER BY p.nome ASC
            """)
            produtos_estoque = cursor.fetchall()
            cursor.close()
        except Error as e:
            print("Erro ao carregar estoque:", e)
            flash("Erro ao carregar o estoque.", "danger")
        finally:
            conexao.close()

    return render_template("estoque.html", produtos=produtos_estoque, estoque=produtos_estoque)


@app.route("/entrada_estoque", methods=["GET", "POST"])
@app.route("/estoque/entrada", methods=["GET", "POST"])
def entrada_estoque():
    conexao = conectar()

    if request.method == "POST":
        id_produto = request.form.get("id_produto")
        id_fornecedor = request.form.get("id_fornecedor") or None
        numero_lote = request.form.get("numero_lote")
        data_validade = request.form.get("data_validade")
        quantidade = int(request.form.get("quantidade", 0) or 0)
        preco_custo = float(request.form.get("preco_custo", 0.0) or 0.0)

        if conexao:
            try:
                cursor = conexao.cursor()
                cursor.execute("""
                    INSERT INTO lotes (id_produto, id_fornecedor, numero_lote, data_fabricacao,
                                       data_validade, quantidade_inicial, quantidade_atual, preco_custo)
                    VALUES (%s, %s, %s, CURDATE(), %s, %s, %s, %s)
                """, (id_produto, id_fornecedor, numero_lote, data_validade,
                      quantidade, quantidade, preco_custo))
                conexao.commit()
                cursor.close()
                flash("Entrada de estoque cadastrada com sucesso!", "success")
                return redirect(url_for("estoque"))
            except Error as e:
                conexao.rollback()
                flash(f"Erro ao cadastrar lote: {e}", "danger")
            finally:
                conexao.close()
                conexao = None

    produtos = []
    fornecedores = []
    if conexao is None:
        conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("SELECT id_produto, nome FROM produtos WHERE ativo = TRUE ORDER BY nome ASC")
            produtos = cursor.fetchall()
            cursor.execute("SELECT id_fornecedor, razao_social AS nome FROM fornecedores ORDER BY razao_social ASC")
            fornecedores = cursor.fetchall()
            cursor.close()
        except Error as e:
            print("Erro entrada estoque:", e)
        finally:
            conexao.close()

    return render_template("entrada_estoque.html", produtos=produtos, fornecedores=fornecedores)


@app.route("/saida_estoque")
@app.route("/estoque/saida")
def saida_estoque():
    return render_template("saida_estoque.html")


# ==========================================
# 6. VENDAS
# ==========================================
@app.route("/vendas", methods=["GET", "POST"])
def vendas():
    conexao = conectar()

    if request.method == "POST":
        id_cliente = request.form.get("id_cliente") or None
        id_lote = request.form.get("id_lote")
        quantidade = int(request.form.get("quantidade", 1) or 1)

        if not id_lote:
            flash("Selecione um produto/lote válido!", "warning")
            if conexao:
                conexao.close()
            return redirect(url_for("vendas"))

        if conexao:
            try:
                cursor = conexao.cursor(dictionary=True)
                cursor.execute("""
                    SELECT l.id_lote, l.id_produto, l.quantidade_atual, p.preco_venda
                    FROM lotes l
                    JOIN produtos p ON l.id_produto = p.id_produto
                    WHERE l.id_lote = %s
                """, (id_lote,))
                lote = cursor.fetchone()

                if not lote or lote["quantidade_atual"] < quantidade:
                    flash("Estoque insuficiente para este lote!", "danger")
                    return redirect(url_for("vendas"))

                preco_unitario = float(lote["preco_venda"])
                subtotal = preco_unitario * quantidade

                cursor.execute("SELECT id_caixa FROM caixas LIMIT 1")
                caixa = cursor.fetchone()
                id_caixa = caixa["id_caixa"] if caixa else None

                # Sem login neste arquivo: usa o primeiro usuário cadastrado, se existir
                cursor.execute("SELECT id_usuario FROM usuarios LIMIT 1")
                usuario = cursor.fetchone()
                id_usuario = usuario["id_usuario"] if usuario else None

                cursor.execute("""
                    INSERT INTO vendas (id_caixa, id_cliente, id_usuario, subtotal, desconto, total, status)
                    VALUES (%s, %s, %s, %s, 0.00, %s, 'FINALIZADA')
                """, (id_caixa, id_cliente, id_usuario, subtotal, subtotal))
                id_venda = cursor.lastrowid

                cursor.execute("""
                    INSERT INTO itens_venda (id_venda, id_produto, id_lote, quantidade, preco_unitario, subtotal)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (id_venda, lote["id_produto"], id_lote, quantidade, preco_unitario, subtotal))

                nova_qtd = lote["quantidade_atual"] - quantidade
                cursor.execute("UPDATE lotes SET quantidade_atual = %s WHERE id_lote = %s",
                               (nova_qtd, id_lote))

                conexao.commit()
                cursor.close()
                flash("Venda realizada com sucesso!", "success")
            except Error as e:
                conexao.rollback()
                print("Erro ao processar venda:", e)
                flash(f"Erro ao realizar venda: {e}", "danger")
            finally:
                conexao.close()
        return redirect(url_for("vendas"))

    clientes = []
    produtos_lotes = []
    lista_vendas = []
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)
            cursor.execute("SELECT id_cliente, nome FROM clientes ORDER BY nome ASC")
            clientes = cursor.fetchall()

            cursor.execute("""
                SELECT l.id_lote, p.nome AS produto, l.numero_lote,
                       l.quantidade_atual, p.preco_venda
                FROM lotes l
                JOIN produtos p ON l.id_produto = p.id_produto
                WHERE l.quantidade_atual > 0 AND p.ativo = TRUE
                ORDER BY p.nome ASC
            """)
            produtos_lotes = cursor.fetchall()

            cursor.execute("""
                SELECT v.id_venda,
                       COALESCE(c.nome, 'Cliente não informado') AS cliente,
                       v.total, v.status, v.data_venda
                FROM vendas v
                LEFT JOIN clientes c ON v.id_cliente = c.id_cliente
                ORDER BY v.id_venda DESC LIMIT 50
            """)
            lista_vendas = cursor.fetchall()
            cursor.close()
        except Error as e:
            print("Erro ao carregar vendas:", e)
            flash("Erro ao carregar a tela de vendas.", "danger")
        finally:
            conexao.close()

    return render_template("vendas.html", clientes=clientes, produtos=produtos_lotes,
                           vendas=lista_vendas)


# ==========================================
# 7. RELATÓRIOS
# ==========================================
@app.route("/relatorios")
def relatorios():
    vendas_hoje_total = 0.0
    total_vendas_mes = 0.0
    historico_vendas = []
    detalhes_lotes = []
    total_entradas = 0
    total_saidas = 0
    saldo_estoque = 0

    conexao = conectar()
    if conexao:
        try:
            cursor = conexao.cursor(dictionary=True)

            cursor.execute(
                "SELECT COALESCE(SUM(total), 0) AS total FROM vendas "
                "WHERE DATE(data_venda) = CURDATE() AND status = 'FINALIZADA'"
            )
            vendas_hoje_total = float(cursor.fetchone()["total"])

            cursor.execute(
                "SELECT COALESCE(SUM(total), 0) AS total FROM vendas "
                "WHERE MONTH(data_venda) = MONTH(CURDATE()) "
                "AND YEAR(data_venda) = YEAR(CURDATE()) AND status = 'FINALIZADA'"
            )
            total_vendas_mes = float(cursor.fetchone()["total"])

            cursor.execute("""
                SELECT v.id_venda, v.data_venda,
                       COALESCE(c.nome, 'Cliente Avulso') AS cliente,
                       COALESCE(p.nome, 'Produto') AS produto,
                       COALESCE(iv.quantidade, 1) AS qtd,
                       v.total
                FROM vendas v
                LEFT JOIN clientes c ON v.id_cliente = c.id_cliente
                LEFT JOIN itens_venda iv ON v.id_venda = iv.id_venda
                LEFT JOIN produtos p ON iv.id_produto = p.id_produto
                ORDER BY v.id_venda DESC LIMIT 20
            """)
            historico_vendas = cursor.fetchall()

            cursor.execute("""
                SELECT p.nome AS produto, l.numero_lote,
                       l.quantidade_inicial AS entradas,
                       (l.quantidade_inicial - l.quantidade_atual) AS saidas,
                       l.quantidade_atual AS saldo_atual,
                       l.data_validade
                FROM lotes l
                JOIN produtos p ON l.id_produto = p.id_produto
                ORDER BY p.nome ASC
            """)
            detalhes_lotes = cursor.fetchall()

            cursor.execute(
                "SELECT COALESCE(SUM(quantidade_inicial), 0) AS inicial, "
                "COALESCE(SUM(quantidade_atual), 0) AS atual FROM lotes"
            )
            totais = cursor.fetchone()
            if totais:
                total_entradas = totais["inicial"]
                saldo_estoque = totais["atual"]
                total_saidas = total_entradas - saldo_estoque

            cursor.close()
        except Error as e:
            print("Erro ao carregar relatórios:", e)
            flash("Erro ao carregar os relatórios.", "danger")
        finally:
            conexao.close()

    return render_template(
        "relatorios.html",
        vendas_hoje_total=vendas_hoje_total,
        total_vendas_mes=total_vendas_mes,
        vendas=historico_vendas,
        lotes=detalhes_lotes,
        total_entradas=total_entradas,
        total_saidas=total_saidas,
        saldo_estoque=saldo_estoque
    )


if __name__ == "__main__":
    app.run(debug=True)