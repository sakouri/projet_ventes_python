import tkinter as tk
from app.ui_import import ImportFrame
from db.database import init_db

def main():
    init_db()
    root = tk.Tk()
    root.title("Projet Ventes - Import CSV")
    root.geometry("1100x650")
    frame = ImportFrame(root)
    frame.pack(fill="both", expand=True)
    root.mainloop()

if __name__ == "__main__":
    main()
