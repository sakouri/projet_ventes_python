import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import csv
from datetime import datetime
from db.database import (
    import_sales, list_imports, get_import_summary, delete_import, export_import_to_csv,
    list_distinct_values, insert_manual_sale, list_sales, get_sale_by_id, update_sale, cancel_sale
)

class ImportFrame(tk.Frame):
    def __init__(self, master):
        super().__init__(master)
        self.file_path = tk.StringVar(value="")

        top = tk.Frame(self)
        top.pack(fill="x", padx=10, pady=10)

        tk.Button(top, text="Choisir un fichier CSV", command=self.choose_file).pack(side="left")
        tk.Entry(top, textvariable=self.file_path, width=80).pack(side="left", padx=10)

        options = tk.Frame(self)
        options.pack(fill="x", padx=10, pady=(0, 10))

        tk.Label(options, text="Séparateur :").pack(side="left")
        self.sep_var = tk.StringVar(value=",")
        ttk.Combobox(options, textvariable=self.sep_var, values=[",", ";"], width=5, state="readonly").pack(side="left", padx=5)

        tk.Label(options, text="Encodage :").pack(side="left", padx=(20, 0))
        self.enc_var = tk.StringVar(value="utf-8")
        ttk.Combobox(options, textvariable=self.enc_var, values=["utf-8", "latin-1"], width=10, state="readonly").pack(side="left", padx=5)

        tk.Button(options, text="Prévisualiser (30 lignes)", command=self.preview_file).pack(side="left", padx=20)
        tk.Button(options, text="Analyser le fichier complet", command=self.analyze_file).pack(side="left")
        tk.Button(options, text="Importer dans la base", command=self.import_to_db).pack(side="left", padx=10)
        tk.Button(options, text="Rafraîchir historique", command=self.refresh_imports).pack(side="left", padx=10)
        tk.Button(options, text="Saisie manuelle", command=self.open_manual_window).pack(side="left", padx=10)

        self.status_label = tk.Label(self, text="", fg="blue")
        self.status_label.pack(fill="x", padx=10)

        main = tk.PanedWindow(self, orient="horizontal", sashrelief="raised")
        main.pack(fill="both", expand=True, padx=10, pady=10)

        left = tk.Frame(main)
        right = tk.Frame(main)
        main.add(left, stretch="always")
        main.add(right)

        left_top = tk.LabelFrame(left, text="Prévisualisation CSV")
        left_top.pack(fill="both", expand=True)

        table_frame = tk.Frame(left_top)
        table_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.tree = ttk.Treeview(table_frame, show="headings")
        self.tree.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)

        left_bottom = tk.LabelFrame(left, text="Ventes (récentes) - double clic pour ouvrir")
        left_bottom.pack(fill="both", expand=False, pady=(10, 0))

        sales_frame = tk.Frame(left_bottom)
        sales_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.sales_tree = ttk.Treeview(
            sales_frame,
            show="headings",
            columns=["id", "date", "produit", "client", "quantite", "total", "canal", "statut"],
            height=8
        )
        self.sales_tree.pack(side="left", fill="both", expand=True)

        sb2 = ttk.Scrollbar(sales_frame, orient="vertical", command=self.sales_tree.yview)
        sb2.pack(side="right", fill="y")
        self.sales_tree.configure(yscrollcommand=sb2.set)

        for c, w in [("id", 60), ("date", 90), ("produit", 160), ("client", 160), ("quantite", 80), ("total", 90), ("canal", 100), ("statut", 80)]:
            self.sales_tree.heading(c, text=c)
            self.sales_tree.column(c, width=w, anchor="w")

        self.sales_tree.bind("<Double-1>", self.open_sale_window)

        sales_btns = tk.Frame(left_bottom)
        sales_btns.pack(fill="x", padx=5, pady=(0, 5))
        tk.Button(sales_btns, text="Rafraîchir ventes", command=self.refresh_sales).pack(side="left")

        tk.Label(right, text="Historique des imports").pack(anchor="w")

        self.imports_tree = ttk.Treeview(
            right,
            show="headings",
            columns=["id", "date_import", "fichier", "nb_lignes", "nb_erreurs"],
            height=18
        )
        self.imports_tree.pack(fill="both", expand=True, pady=(5, 10))
        self.imports_tree.heading("id", text="id")
        self.imports_tree.heading("date_import", text="date_import")
        self.imports_tree.heading("fichier", text="fichier")
        self.imports_tree.heading("nb_lignes", text="nb_lignes")
        self.imports_tree.heading("nb_erreurs", text="nb_erreurs")
        self.imports_tree.column("id", width=60, anchor="w")
        self.imports_tree.column("date_import", width=150, anchor="w")
        self.imports_tree.column("fichier", width=220, anchor="w")
        self.imports_tree.column("nb_lignes", width=90, anchor="w")
        self.imports_tree.column("nb_erreurs", width=90, anchor="w")
        self.imports_tree.bind("<<TreeviewSelect>>", self.on_select_import)

        btns = tk.Frame(right)
        btns.pack(fill="x")

        self.summary_label = tk.Label(right, text="", justify="left", anchor="w")
        self.summary_label.pack(fill="x", pady=(10, 5))

        self.delete_btn = tk.Button(btns, text="Annuler cet import", command=self.cancel_selected_import, state="disabled")
        self.delete_btn.pack(side="left")

        self.export_btn = tk.Button(btns, text="Exporter cet import (CSV)", command=self.export_selected_import, state="disabled")
        self.export_btn.pack(side="left", padx=10)

        self.refresh_imports()
        self.refresh_sales()

    def choose_file(self):
        path = filedialog.askopenfilename(
            title="Sélectionner un fichier CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if path:
            self.file_path.set(path)

    def preview_file(self):
        path = self.file_path.get().strip()
        if not path:
            messagebox.showwarning("Attention", "Choisis d'abord un fichier CSV.")
            return

        sep = self.sep_var.get()
        enc = self.enc_var.get()

        try:
            with open(path, "r", encoding=enc, newline="") as f:
                reader = csv.reader(f, delimiter=sep)
                headers = next(reader)

                missing = self._check_required_columns(headers)
                if missing:
                    self.status_label.config(text="Colonnes manquantes : " + ", ".join(missing), fg="red")
                else:
                    self.status_label.config(text="Colonnes obligatoires OK", fg="green")

                rows = []
                for i, row in enumerate(reader):
                    rows.append(row)
                    if i >= 29:
                        break

            self._fill_tree(headers, rows)

        except UnicodeDecodeError:
            messagebox.showerror("Erreur encodage", "Impossible de lire le fichier avec cet encodage. Essaie 'latin-1'.")
        except StopIteration:
            messagebox.showerror("Erreur", "Fichier vide ou illisible.")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur est survenue :\n{e}")

    def analyze_file(self):
        path = self.file_path.get().strip()
        if not path:
            messagebox.showwarning("Attention", "Choisis d'abord un fichier CSV.")
            return

        sep = self.sep_var.get()
        enc = self.enc_var.get()

        try:
            with open(path, "r", encoding=enc, newline="") as f:
                reader = csv.DictReader(f, delimiter=sep)
                headers = reader.fieldnames or []
                missing_cols = self._check_required_columns(headers)
                if missing_cols:
                    self.status_label.config(text="Colonnes manquantes : " + ", ".join(missing_cols), fg="red")
                    messagebox.showerror("Erreur", "Colonnes obligatoires manquantes.")
                    return
                else:
                    self.status_label.config(text="Colonnes obligatoires OK", fg="green")

                total_rows = 0
                valid_rows = 0
                error_rows = 0
                duplicate_rows = 0
                seen_keys = set()
                first_errors = []

                for row in reader:
                    total_rows += 1
                    errors, key = self._validate_row(row)

                    if key is not None:
                        if key in seen_keys:
                            duplicate_rows += 1
                            errors.append("Doublon")
                        else:
                            seen_keys.add(key)

                    if errors:
                        error_rows += 1
                        if len(first_errors) < 50:
                            first_errors.append((row, errors))
                    else:
                        valid_rows += 1

            msg = (
                f"Lignes lues : {total_rows}\n"
                f"Lignes valides : {valid_rows}\n"
                f"Lignes avec erreurs : {error_rows}\n"
                f"Doublons détectés : {duplicate_rows}\n"
            )
            messagebox.showinfo("Rapport analyse", msg)

            if first_errors:
                self._show_errors_window(first_errors)

        except UnicodeDecodeError:
            messagebox.showerror("Erreur encodage", "Impossible de lire le fichier avec cet encodage. Essaie 'latin-1'.")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur est survenue :\n{e}")

    def import_to_db(self):
        path = self.file_path.get().strip()
        if not path:
            messagebox.showwarning("Attention", "Choisis d'abord un fichier CSV.")
            return

        sep = self.sep_var.get()
        enc = self.enc_var.get()

        try:
            with open(path, "r", encoding=enc, newline="") as f:
                reader = csv.DictReader(f, delimiter=sep)
                headers = reader.fieldnames or []
                missing_cols = self._check_required_columns(headers)
                if missing_cols:
                    self.status_label.config(text="Colonnes manquantes : " + ", ".join(missing_cols), fg="red")
                    messagebox.showerror("Erreur", "Colonnes obligatoires manquantes.")
                    return
                else:
                    self.status_label.config(text="Colonnes obligatoires OK", fg="green")

                total_rows = 0
                nb_erreurs = 0
                nb_doublons = 0
                cleaned_sales = []
                seen_keys = set()

                for row in reader:
                    total_rows += 1
                    errors, key = self._validate_row(row)

                    if key is not None:
                        if key in seen_keys:
                            nb_doublons += 1
                            errors.append("Doublon")
                        else:
                            seen_keys.add(key)

                    if errors:
                        nb_erreurs += 1
                        continue

                    cleaned_sales.append(self._clean_row(row))

            if not cleaned_sales:
                messagebox.showwarning("Attention", "Aucune ligne valide à importer.")
                return

            import_id = import_sales(path, cleaned_sales, total_rows, nb_erreurs)

            msg = (
                f"Import terminé\n"
                f"import_id : {import_id}\n"
                f"Lignes lues : {total_rows}\n"
                f"Lignes importées : {len(cleaned_sales)}\n"
                f"Lignes rejetées : {nb_erreurs}\n"
                f"Doublons rejetés : {nb_doublons}\n"
            )
            messagebox.showinfo("Import", msg)

            self.refresh_imports()
            self.refresh_sales()

        except UnicodeDecodeError:
            messagebox.showerror("Erreur encodage", "Impossible de lire le fichier avec cet encodage. Essaie 'latin-1'.")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur est survenue :\n{e}")

    def refresh_imports(self):
        for i in self.imports_tree.get_children():
            self.imports_tree.delete(i)

        rows = list_imports(200)
        for r in rows:
            self.imports_tree.insert("", "end", values=r)

        self.summary_label.config(text="")
        self.delete_btn.config(state="disabled")
        self.export_btn.config(state="disabled")

    def on_select_import(self, event):
        sel = self.imports_tree.selection()
        if not sel:
            self.summary_label.config(text="")
            self.delete_btn.config(state="disabled")
            self.export_btn.config(state="disabled")
            return

        values = self.imports_tree.item(sel[0], "values")
        import_id = int(values[0])

        nb_ventes, date_min, date_max = get_import_summary(import_id)
        self.summary_label.config(text=f"import_id: {import_id}\nventes liées: {nb_ventes}\npériode: {date_min} -> {date_max}")
        self.delete_btn.config(state="normal")
        self.export_btn.config(state="normal")

    def cancel_selected_import(self):
        sel = self.imports_tree.selection()
        if not sel:
            return

        import_id = int(self.imports_tree.item(sel[0], "values")[0])
        ok = messagebox.askyesno("Confirmation", f"Supprimer l'import {import_id} et ses ventes ?")
        if not ok:
            return

        try:
            delete_import(import_id)
            self.refresh_imports()
            self.refresh_sales()
            messagebox.showinfo("OK", "Import supprimé.")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur est survenue :\n{e}")

    def export_selected_import(self):
        sel = self.imports_tree.selection()
        if not sel:
            return

        import_id = int(self.imports_tree.item(sel[0], "values")[0])

        out_path = filedialog.asksaveasfilename(
            title="Exporter l'import en CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if not out_path:
            return

        try:
            n = export_import_to_csv(import_id, out_path, delimiter=";", encoding="utf-8")
            messagebox.showinfo("Export", f"Export terminé\nlignes exportées : {n}\nfichier : {out_path}")
        except Exception as e:
            messagebox.showerror("Erreur", f"Une erreur est survenue :\n{e}")

    def refresh_sales(self):
        for i in self.sales_tree.get_children():
            self.sales_tree.delete(i)
        for r in list_sales(300):
            self.sales_tree.insert("", "end", values=r)

    def open_manual_window(self):
        win = tk.Toplevel(self)
        win.title("Saisie manuelle d'une vente")
        win.geometry("520x560")
        win.grid_columnconfigure(1, weight=1)

        produits = list_distinct_values("produit_nom")
        clients = list_distinct_values("client_nom")
        categories = list_distinct_values("categorie")
        canaux = list_distinct_values("canal")
        vendeurs = list_distinct_values("vendeur")
        villes = list_distinct_values("ville")
        paiements = list_distinct_values("mode_paiement")

        vars_ = {
            "date_vente": tk.StringVar(value=datetime.now().strftime("%Y-%m-%d")),
            "facture_id": tk.StringVar(value=""),
            "client_nom": tk.StringVar(value=""),
            "produit_nom": tk.StringVar(value=""),
            "categorie": tk.StringVar(value=""),
            "canal": tk.StringVar(value=""),
            "vendeur": tk.StringVar(value=""),
            "ville": tk.StringVar(value=""),
            "mode_paiement": tk.StringVar(value=""),
            "quantite": tk.StringVar(value="1"),
            "prix_unitaire": tk.StringVar(value=""),
            "remise": tk.StringVar(value="0"),
        }

        def row(label, widget, r):
            tk.Label(win, text=label).grid(row=r, column=0, sticky="w", padx=10, pady=6)
            widget.grid(row=r, column=1, sticky="ew", padx=10, pady=6)

        row("date_vente (YYYY-MM-DD)", tk.Entry(win, textvariable=vars_["date_vente"]), 0)
        row("facture_id", tk.Entry(win, textvariable=vars_["facture_id"]), 1)
        row("client_nom", ttk.Combobox(win, textvariable=vars_["client_nom"], values=clients, state="normal"), 2)
        row("produit_nom", ttk.Combobox(win, textvariable=vars_["produit_nom"], values=produits, state="normal"), 3)
        row("categorie", ttk.Combobox(win, textvariable=vars_["categorie"], values=categories, state="normal"), 4)
        row("canal", ttk.Combobox(win, textvariable=vars_["canal"], values=canaux, state="normal"), 5)
        row("vendeur", ttk.Combobox(win, textvariable=vars_["vendeur"], values=vendeurs, state="normal"), 6)
        row("ville", ttk.Combobox(win, textvariable=vars_["ville"], values=villes, state="normal"), 7)
        row("mode_paiement", ttk.Combobox(win, textvariable=vars_["mode_paiement"], values=paiements, state="normal"), 8)
        row("quantite", tk.Entry(win, textvariable=vars_["quantite"]), 9)
        row("prix_unitaire", tk.Entry(win, textvariable=vars_["prix_unitaire"]), 10)
        row("remise (0 à 1)", tk.Entry(win, textvariable=vars_["remise"]), 11)

        total_var = tk.StringVar(value="")
        row("total (calculé)", tk.Entry(win, textvariable=total_var, state="readonly"), 12)

        def to_float(s):
            s = (s or "").strip().replace(",", ".")
            if s == "":
                return None
            try:
                return float(s)
            except Exception:
                return None

        def compute_total(*args):
            q = to_float(vars_["quantite"].get())
            p = to_float(vars_["prix_unitaire"].get())
            r = to_float(vars_["remise"].get())
            if q is None or p is None or r is None:
                total_var.set("")
                return
            total_var.set(str(q * p * (1 - r)))

        vars_["quantite"].trace_add("write", compute_total)
        vars_["prix_unitaire"].trace_add("write", compute_total)
        vars_["remise"].trace_add("write", compute_total)
        compute_total()

        def save():
            date_vente = vars_["date_vente"].get().strip()
            if not self._is_valid_date(date_vente):
                messagebox.showerror("Erreur", "date_vente invalide")
                return

            produit_nom = vars_["produit_nom"].get().strip()
            if produit_nom == "":
                messagebox.showerror("Erreur", "produit_nom obligatoire")
                return

            q = to_float(vars_["quantite"].get())
            p = to_float(vars_["prix_unitaire"].get())
            r = to_float(vars_["remise"].get())

            if q is None or q <= 0:
                messagebox.showerror("Erreur", "quantite invalide")
                return
            if p is None or p <= 0:
                messagebox.showerror("Erreur", "prix_unitaire invalide")
                return
            if r is None or r < 0 or r > 1:
                messagebox.showerror("Erreur", "remise invalide")
                return

            total = q * p * (1 - r)
            vente = {
                "date_vente": date_vente,
                "facture_id": vars_["facture_id"].get().strip() or None,
                "client_nom": vars_["client_nom"].get().strip() or None,
                "produit_nom": produit_nom,
                "categorie": vars_["categorie"].get().strip() or None,
                "canal": vars_["canal"].get().strip() or None,
                "vendeur": vars_["vendeur"].get().strip() or None,
                "ville": vars_["ville"].get().strip() or None,
                "mode_paiement": vars_["mode_paiement"].get().strip() or None,
                "quantite": q,
                "prix_unitaire": p,
                "remise": r,
                "total": total,
                "statut": "VALIDE",
                "motif_annulation": None,
                "date_saisie": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }

            sale_id = insert_manual_sale(vente)
            messagebox.showinfo("OK", f"Vente ajoutée (id={sale_id})")
            self.refresh_sales()
            win.destroy()

        btns = tk.Frame(win)
        btns.grid(row=13, column=0, columnspan=2, padx=10, pady=15, sticky="w")
        tk.Button(btns, text="Enregistrer", command=save).pack(side="left")
        tk.Button(btns, text="Annuler", command=win.destroy).pack(side="left", padx=10)

    def open_sale_window(self, event):
        sel = self.sales_tree.selection()
        if not sel:
            return

        sale_id = int(self.sales_tree.item(sel[0], "values")[0])
        sale = get_sale_by_id(sale_id)
        if not sale:
            return

        win = tk.Toplevel(self)
        win.title(f"Fiche vente {sale_id}")
        win.geometry("520x650")
        win.grid_columnconfigure(1, weight=1)

        fields = [
            "date_vente", "facture_id", "client_nom", "produit_nom",
            "categorie", "canal", "vendeur", "ville", "mode_paiement",
            "quantite", "prix_unitaire", "remise"
        ]

        vars_ = {f: tk.StringVar(value=str(sale.get(f) or "")) for f in fields}
        total_var = tk.StringVar(value=str(sale.get("total") or ""))
        motif_var = tk.StringVar(value=str(sale.get("motif_annulation") or ""))

        def row(label, widget, r):
            tk.Label(win, text=label).grid(row=r, column=0, sticky="w", padx=10, pady=6)
            widget.grid(row=r, column=1, sticky="ew", padx=10, pady=6)

        r = 0
        for f in fields:
            row(f, tk.Entry(win, textvariable=vars_[f]), r)
            r += 1

        row("total (calculé)", tk.Entry(win, textvariable=total_var, state="readonly"), r)
        r += 1

        row("motif_annulation", tk.Entry(win, textvariable=motif_var), r)
        r += 1

        def to_float(s):
            s = (s or "").strip().replace(",", ".")
            if s == "":
                return None
            try:
                return float(s)
            except Exception:
                return None

        def compute_total(*args):
            q = to_float(vars_["quantite"].get())
            p = to_float(vars_["prix_unitaire"].get())
            rem = to_float(vars_["remise"].get())
            if q is None or p is None or rem is None:
                total_var.set("")
                return
            total_var.set(str(q * p * (1 - rem)))

        vars_["quantite"].trace_add("write", compute_total)
        vars_["prix_unitaire"].trace_add("write", compute_total)
        vars_["remise"].trace_add("write", compute_total)
        compute_total()

        def save():
            date_vente = vars_["date_vente"].get().strip()
            if not self._is_valid_date(date_vente):
                messagebox.showerror("Erreur", "date_vente invalide")
                return

            produit_nom = vars_["produit_nom"].get().strip()
            if produit_nom == "":
                messagebox.showerror("Erreur", "produit_nom obligatoire")
                return

            q = to_float(vars_["quantite"].get())
            p = to_float(vars_["prix_unitaire"].get())
            rem = to_float(vars_["remise"].get())

            if q is None or q <= 0:
                messagebox.showerror("Erreur", "quantite invalide")
                return
            if p is None or p <= 0:
                messagebox.showerror("Erreur", "prix_unitaire invalide")
                return
            if rem is None or rem < 0 or rem > 1:
                messagebox.showerror("Erreur", "remise invalide")
                return

            total = q * p * (1 - rem)

            vente = {
                "date_vente": date_vente,
                "facture_id": vars_["facture_id"].get().strip() or None,
                "client_nom": vars_["client_nom"].get().strip() or None,
                "produit_nom": produit_nom,
                "categorie": vars_["categorie"].get().strip() or None,
                "canal": vars_["canal"].get().strip() or None,
                "vendeur": vars_["vendeur"].get().strip() or None,
                "ville": vars_["ville"].get().strip() or None,
                "mode_paiement": vars_["mode_paiement"].get().strip() or None,
                "quantite": q,
                "prix_unitaire": p,
                "remise": rem,
                "total": total,
                "statut": sale.get("statut") or "VALIDE",
                "motif_annulation": motif_var.get().strip() or None
            }

            update_sale(sale_id, vente)
            messagebox.showinfo("OK", "Vente mise à jour")
            self.refresh_sales()
            win.destroy()

        def cancel_this_sale():
            if (sale.get("statut") or "VALIDE") == "ANNULEE":
                messagebox.showwarning("Attention", "Cette vente est déjà annulée")
                return

            motif = motif_var.get().strip()
            if motif == "":
                messagebox.showerror("Erreur", "motif obligatoire pour annuler")
                return

            ok = messagebox.askyesno("Confirmation", "Annuler cette vente ?")
            if not ok:
                return

            try:
                cancel_sale(sale_id, motif)
                messagebox.showinfo("OK", "Vente annulée")
                self.refresh_sales()
                win.destroy()
            except Exception as e:
                messagebox.showerror("Erreur", str(e))

        btns = tk.Frame(win)
        btns.grid(row=r, column=0, columnspan=2, padx=10, pady=15, sticky="w")
        tk.Button(btns, text="Enregistrer", command=save).pack(side="left")
        tk.Button(btns, text="Annuler la vente", command=cancel_this_sale).pack(side="left", padx=10)
        tk.Button(btns, text="Fermer", command=win.destroy).pack(side="left", padx=10)

    def _check_required_columns(self, headers):
        headers_set = set(h.strip() for h in headers if h is not None)

        missing = []
        if "date_vente" not in headers_set:
            missing.append("date_vente")
        if "quantite" not in headers_set:
            missing.append("quantite")
        if ("prix_unitaire" not in headers_set) and ("total" not in headers_set):
            missing.append("prix_unitaire OU total")
        if ("produit_nom" not in headers_set) and ("produit_id" not in headers_set):
            missing.append("produit_nom OU produit_id")
        return missing

    def _validate_row(self, row):
        errors = []

        date_str = (row.get("date_vente") or "").strip()
        if not date_str:
            errors.append("date_vente manquante")
        elif not self._is_valid_date(date_str):
            errors.append("date_vente invalide")

        produit_nom = (row.get("produit_nom") or "").strip()
        produit_id = (row.get("produit_id") or "").strip()
        if not produit_nom and not produit_id:
            errors.append("produit manquant")

        qte = self._to_float((row.get("quantite") or "").strip())
        if qte is None:
            errors.append("quantite non numérique")
        elif qte <= 0:
            errors.append("quantite <= 0")

        prix_str = (row.get("prix_unitaire") or "").strip()
        prix = self._to_float(prix_str) if prix_str != "" else None
        if prix is not None and prix <= 0:
            errors.append("prix_unitaire <= 0")

        remise_str = (row.get("remise") or "").strip()
        remise = 0.0 if remise_str == "" else self._to_float(remise_str)
        if remise is None:
            errors.append("remise non numérique")
        elif remise < 0 or remise > 1:
            errors.append("remise hors [0,1]")

        total_str = (row.get("total") or "").strip()
        total = self._to_float(total_str) if total_str != "" else None
        if total is not None and total < 0:
            errors.append("total négatif")

        if qte is not None and remise is not None:
            if prix is not None:
                computed = qte * prix * (1 - remise)
                if total is not None:
                    if abs(total - computed) > max(0.01, 0.01 * computed):
                        errors.append("total incohérent")
            else:
                if total is None:
                    errors.append("prix_unitaire ou total manquant")

        facture_id = (row.get("facture_id") or "").strip()
        prod_key = produit_id if produit_id else produit_nom
        key = None
        if facture_id and prod_key and date_str:
            key = (facture_id, prod_key, date_str)

        return errors, key

    def _clean_row(self, row):
        date_vente = (row.get("date_vente") or "").strip()
        facture_id = (row.get("facture_id") or "").strip() or None
        client_nom = (row.get("client_nom") or "").strip() or None
        produit_nom = (row.get("produit_nom") or "").strip()
        categorie = (row.get("categorie") or "").strip() or None
        canal = (row.get("canal") or "").strip() or None
        vendeur = (row.get("vendeur") or "").strip() or None
        ville = (row.get("ville") or "").strip() or None
        mode_paiement = (row.get("mode_paiement") or "").strip() or None

        quantite = self._to_float((row.get("quantite") or "").strip())
        prix_unitaire = self._to_float((row.get("prix_unitaire") or "").strip()) if (row.get("prix_unitaire") or "").strip() != "" else None

        remise_str = (row.get("remise") or "").strip()
        remise = 0.0 if remise_str == "" else self._to_float(remise_str)

        total_str = (row.get("total") or "").strip()
        total = self._to_float(total_str) if total_str != "" else None

        if total is None and prix_unitaire is not None and quantite is not None and remise is not None:
            total = quantite * prix_unitaire * (1 - remise)

        return {
            "date_vente": date_vente,
            "facture_id": facture_id,
            "client_nom": client_nom,
            "produit_nom": produit_nom,
            "categorie": categorie,
            "canal": canal,
            "vendeur": vendeur,
            "ville": ville,
            "mode_paiement": mode_paiement,
            "quantite": quantite,
            "prix_unitaire": prix_unitaire,
            "remise": remise if remise is not None else 0.0,
            "total": total,
            "statut": "VALIDE",
            "motif_annulation": None,
            "date_saisie": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    def _is_valid_date(self, s):
        try:
            datetime.strptime(s, "%Y-%m-%d")
            return True
        except Exception:
            return False

    def _to_float(self, s):
        if s is None:
            return None
        s = str(s).strip()
        if s == "":
            return None
        s = s.replace(",", ".")
        try:
            return float(s)
        except Exception:
            return None

    def _fill_tree(self, headers, rows):
        for col in self.tree["columns"]:
            self.tree.heading(col, text="")
        self.tree.delete(*self.tree.get_children())

        self.tree["columns"] = headers
        for h in headers:
            self.tree.heading(h, text=h)
            self.tree.column(h, width=120, anchor="w")

        for row in rows:
            if len(row) < len(headers):
                row = row + [""] * (len(headers) - len(row))
            self.tree.insert("", "end", values=row)

    def _show_errors_window(self, errors_list):
        win = tk.Toplevel(self)
        win.title("Exemples d'erreurs (max 50)")
        win.geometry("1200x500")

        cols = ["erreurs"]
        sample_row = errors_list[0][0]
        for k in sample_row.keys():
            cols.append(k)

        tree = ttk.Treeview(win, show="headings", columns=cols)
        tree.pack(side="left", fill="both", expand=True)

        sb = ttk.Scrollbar(win, orient="vertical", command=tree.yview)
        sb.pack(side="right", fill="y")
        tree.configure(yscrollcommand=sb.set)

        for c in cols:
            tree.heading(c, text=c)
            tree.column(c, width=160, anchor="w")

        for row, errs in errors_list:
            values = [", ".join(errs)]
            for k in sample_row.keys():
                values.append(row.get(k, ""))
            tree.insert("", "end", values=values)
