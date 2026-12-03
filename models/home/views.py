from flask import session, render_template, redirect, url_for, Response
from models.home import home_blu
from data import SourceData



# 主页
@home_blu.route('/')
def index1():
    # 模板渲染
    username = session.get("username")
    if not username:
        return redirect(url_for("user.login"))
    data = SourceData()
    return render_template('index1.html', form=data, title=data.title)


