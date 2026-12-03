import sqlite3
from flask import session, redirect, url_for, request, render_template, jsonify
from models.user import user_blu

# 登录
@user_blu.route("/login", methods=["GET", "POST"])
def login():
    username = session.get("username")

    if username:
        return redirect(url_for("home.index"))

    if request.method == "GET":
        return render_template("login.html")
    
    # 获取参数
    username = request.form.get("username")
    password = request.form.get("password")

    # 校验参数
    if not all([username, password]):
        return render_template("login.html", errmsg="参数不足")

    # 校验数据库中的用户数据
    conn = sqlite3.connect('static\\database\\sensor_data.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
    user = cursor.fetchone()
    conn.close()

    if user:
        # 验证通过
        session["username"] = username
        return redirect(url_for("home.index1"))
    else:
        return render_template("login.html", errmsg="用户名或密码错误")

# 退出登录
@user_blu.route("/logout")
def logout():
    # 删除session数据
    session.pop("username", None)
    # 返回登录页面
    return redirect(url_for("user.login"))
