from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector

import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
# Necessária para usar flash(). Defina SECRET_KEY no seu arquivo .env
app.secret_key = os.getenv('SECRET_KEY', 'troque-esta-chave-em-producao')


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST'),
        user=os.getenv('DB_USER'),
        password=os.getenv('DB_PASSWORD'),
        database=os.getenv('DB_NAME')
    )


@app.route("/")
def home():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("SELECT COUNT(*) AS total FROM produtos")
        total_medicamentos = cursor.fetchone()['total']

        cursor.execute("SELECT COUNT(*) AS total FROM clientes")
        total_clientes = cursor.fetchone()['total']

        cursor.execute("SELECT COALESCE(SUM(total), 0) AS total FROM vendas WHERE DATE(data_venda) = CURDATE()")
        vendas_hoje = cursor.fetchone()['total']

        cursor.execute("SELECT COALESCE(SUM(quantidade_atual), 0) AS total FROM lotes")
        total_estoque = cursor.fetchone()['total']

        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Erro no banco: {e}")
        flash("Não foi possível carregar os dados do dashboard.", "erro")
        total_medicamentos, total_clientes, vendas_hoje, total_estoque = 0, 0, 0.0, 0

    return render_template(
        "index.html",
        total_medicamentos=total_medicamentos,
        total_clientes=total_clientes,
        vendas_hoje=vendas_hoje,
        total_estoque=total_estoque
    )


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


if __name__ == "__main__":
    app.run(debug=True)
