"""Local desktop entry point for processing a labelled cloud and opening its workbench."""

from pathlib import Path
import threading
import queue
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser
from datetime import datetime


def main():
    root = tk.Tk()
    root.title("AutoBIM · 立面几何工作台")
    frm = ttk.Frame(root, padding=22)
    frm.pack(fill="both", expand=True)
    fields = {}

    def field(name, label, ext=None, directory=False, default=""):
        row = len(fields)
        var = tk.StringVar(value=default)
        fields[name] = var
        ttk.Label(frm, text=label).grid(row=row, column=0, sticky="w", pady=6)
        ttk.Entry(frm, textvariable=var, width=50).grid(row=row, column=1, sticky="ew")
        if ext or directory:

            def select():
                p = (
                    filedialog.askdirectory()
                    if directory
                    else filedialog.askopenfilename(
                        filetypes=[(label, ext), ("全部文件", "*")]
                    )
                )
                if p:
                    var.set(p)

            ttk.Button(frm, text="选择", command=select).grid(row=row, column=2, padx=4)

    field("las", "已分类点云（窗类别 3）", "*.las *.laz")
    field("carrier", "矩形墙面 CityGML", "*.gml *.xml")
    field("offset", "同一墙面校准文件（可选）", "*.json")
    field("parent", "输出位置", directory=True)
    field("pixel", "栅格边长（原数据单位）", default="0.25")
    field("depth", "墙面两侧容差（原数据单位）", default="2.5")
    state = tk.StringVar(value="完成后可打开三维模型，复核候选并导出清单。")
    ttk.Label(frm, textvariable=state, wraplength=550).grid(
        row=7, column=0, columnspan=3, sticky="w", pady=12
    )
    events = queue.Queue()
    outputs = []

    def run():
        try:
            data = {k: v.get().strip() for k, v in fields.items()}
            for k in ("las", "carrier"):
                if not Path(data[k]).is_file():
                    raise ValueError("请选择点云和矩形墙面文件")
            if not Path(data["parent"]).is_dir() or not data["parent"]:
                raise ValueError("请选择输出文件夹")
            out = Path(data["parent"]) / datetime.now().strftime(
                "Facade-%Y%m%d-%H%M%S-%f"
            )
            args = (
                Path(data["las"]),
                Path(data["carrier"]),
                out,
                float(data["pixel"]),
                float(data["depth"]),
                Path(data["offset"]) if data["offset"] else None,
            )
        except ValueError as ex:
            messagebox.showerror("检查输入", str(ex))
            return
        start.state(["disabled"])
        launch.state(["disabled"])
        state.set("正在读取点云、拟合窗边并构建工作台…")

        def job():
            try:
                from .geometry import make_project

                n = make_project(*args)
                events.put((True, out, n))
            except Exception as ex:
                events.put((False, str(ex), 0))

        threading.Thread(target=job, daemon=True).start()
        root.after(150, poll)

    def poll():
        try:
            ok, value, n = events.get_nowait()
        except queue.Empty:
            root.after(150, poll)
            return
        start.state(["!disabled"])
        if ok:
            outputs[:] = [value]
            state.set(f"已导出 {n} 个窗候选。目录 {value}")
            launch.state(["!disabled"])
        else:
            state.set("处理失败")
            messagebox.showerror("处理失败", value)

    start = ttk.Button(frm, text="构建项目", command=run)
    start.grid(row=8, column=0)
    launch = ttk.Button(
        frm,
        text="打开本地工作台",
        command=lambda: webbrowser.open(
            (outputs[0] / "workbench.html").resolve().as_uri()
        ),
    )
    launch.grid(row=8, column=1, sticky="w")
    launch.state(["disabled"])
    frm.columnconfigure(1, weight=1)
    root.mainloop()


if __name__ == "__main__":
    main()
