import tkinter as tk
from tkinter import ttk, messagebox
import configparser
import os
import glob
import importlib.util
import re

CONFIG_FILE = 'config.ini'

class DBContextApp:
    def __init__(self, root):
        self.root = root
        self.root.title("DB Context Generator for AI")
        self.root.geometry("900x700")

        self.drivers = {} # Loaded modules {title: module}
        self.load_drivers()
        
        self.config = configparser.ConfigParser()
        self.load_config()

        self.setup_ui()
        self.apply_config_to_ui()

    def load_drivers(self):
        """Scans for db_*.py files and loads them as modules."""
        files = glob.glob("db_*.py")
        for f in files:
            mod_name = os.path.splitext(f)[0]
            try:
                spec = importlib.util.spec_from_file_location(mod_name, f)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                if hasattr(module, 'DB_TITLE'):
                    self.drivers[module.DB_TITLE] = module
            except Exception as e:
                print(f"Error loading {f}: {e}")

    def load_config(self):
        """Loads configuration from file or sets defaults."""
        if os.path.exists(CONFIG_FILE):
            self.config.read(CONFIG_FILE)
        
        if 'SETTINGS' not in self.config:
            self.config['SETTINGS'] = {'last_driver': list(self.drivers.keys())[0] if self.drivers else ''}

    def save_config(self):
        """Saves current configuration to file."""
        with open(CONFIG_FILE, 'w') as configfile:
            self.config.write(configfile)

    def setup_ui(self):
        # --- Connection Settings ---
        frame_conn = ttk.LabelFrame(self.root, text="Connection Settings")
        frame_conn.pack(fill="x", padx=10, pady=5)

        ttk.Label(frame_conn, text="DBMS:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.cb_driver = ttk.Combobox(frame_conn, values=list(self.drivers.keys()), state="readonly")
        self.cb_driver.grid(row=0, column=1, padx=5, pady=5)
        self.cb_driver.bind("<<ComboboxSelected>>", self.on_driver_change)
        
        self.vars = {
            'host': tk.StringVar(), 'port': tk.StringVar(),
            'dbname': tk.StringVar(), 'user': tk.StringVar(),
            'password': tk.StringVar()
        }

        fields = [
            ('Host:', 'host', 0, 2), ('Port:', 'port', 0, 4),
            ('DB Name/Path:', 'dbname', 1, 0),
            ('User:', 'user', 1, 2), ('Password:', 'password', 1, 4)
        ]

        for lbl, key, r, c in fields:
            ttk.Label(frame_conn, text=lbl).grid(row=r, column=c, padx=5, pady=5, sticky="e")
            ent = ttk.Entry(frame_conn, textvariable=self.vars[key])
            ent.grid(row=r, column=c+1, padx=5, pady=5, sticky="ew")
            if key == 'password': ent.config(show="*")

        btn_frame = ttk.Frame(frame_conn)
        btn_frame.grid(row=0, column=6, rowspan=2, padx=10, pady=5)

        ttk.Button(btn_frame, text="Test Connection", command=self.test_connection).pack(fill="x", pady=2)
        ttk.Button(btn_frame, text="Save Settings", command=self.manual_save_config).pack(fill="x", pady=2)

        # --- Input Section ---
        frame_input = ttk.LabelFrame(self.root, text="Input Data (SQL or table list)")
        frame_input.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.txt_input = tk.Text(frame_input, height=8, wrap="word")
        input_scroll = ttk.Scrollbar(frame_input, orient="vertical", command=self.txt_input.yview)
        self.txt_input.configure(yscrollcommand=input_scroll.set)
        self.txt_input.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        input_scroll.pack(side="right", fill="y", pady=5)

        ttk.Button(self.root, text="Generate AI Context", command=self.process_data).pack(fill="x", padx=10, pady=5)

        # --- Result Section ---
        frame_out = ttk.LabelFrame(self.root, text="Result (Prompt)")
        frame_out.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.txt_output = tk.Text(frame_out, height=15, wrap="word")
        output_scroll = ttk.Scrollbar(frame_out, orient="vertical", command=self.txt_output.yview)
        self.txt_output.configure(yscrollcommand=output_scroll.set)
        self.txt_output.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        output_scroll.pack(side="right", fill="y", pady=5)

        ttk.Button(self.root, text="Copy to Clipboard", command=self.copy_to_clipboard).pack(fill="x", padx=10, pady=5)

    def apply_config_to_ui(self):
        last_drv = self.config['SETTINGS'].get('last_driver', '')
        if last_drv in self.drivers:
            self.cb_driver.set(last_drv)
            self.load_driver_settings(last_drv)

    def load_driver_settings(self, drv_name):
        if drv_name in self.config:
            section = self.config[drv_name]
            for key in self.vars:
                self.vars[key].set(section.get(key, ''))
        else:
            # Set default port if no saved settings
            mod = self.drivers.get(drv_name)
            for key in self.vars: self.vars[key].set('')
            if mod: self.vars['port'].set(mod.DEFAULT_PORT)

    def manual_save_config(self):
        drv_name = self.cb_driver.get()
        if not drv_name: return
        
        if drv_name not in self.config:
            self.config.add_section(drv_name)
        
        for key, var in self.vars.items():
            self.config[drv_name][key] = var.get()
        
        self.config['SETTINGS']['last_driver'] = drv_name
        self.save_config()
        messagebox.showinfo("Success", "Settings saved successfully.")        

    def on_driver_change(self, event):
        self.load_driver_settings(self.cb_driver.get())

    def test_connection(self):
        drv_name = self.cb_driver.get()
        if not drv_name: return
        
        mod = self.drivers[drv_name]
        cfg = {k: v.get() for k, v in self.vars.items()}
        
        ok, msg = mod.check_connection(cfg)
        if ok:
            messagebox.showinfo("Success", f"Connected!\n{msg}")
        else:
            messagebox.showerror("Error", f"Connection failed:\n{msg}")

    def process_data(self):
        drv_name = self.cb_driver.get()
        if not drv_name: return

        input_text = self.txt_input.get("1.0", tk.END).strip()
        if not input_text:
            messagebox.showwarning("Warning", "Please enter SQL or table names.")
            return

        mod = self.drivers[drv_name]
        cfg = {k: v.get() for k, v in self.vars.items()}

        try:
            self.root.config(cursor="watch")
            self.root.update()
            
            _, ver_str = mod.check_connection(cfg)
            full_structure = mod.get_structure(cfg)
            
            found_tables = []
            input_lower = input_text.lower()

            for t_name, t_data in full_structure.items():
                pattern = r'(?<!\w)' + re.escape(t_name.lower()) + r'(?!\w)'
                if re.search(pattern, input_lower):
                    found_tables.append((t_name, t_data))

            if not found_tables:
                self.txt_output.delete("1.0", tk.END)
                self.txt_output.insert("1.0", "No matching tables found in database.")
                return

            result = f"Database: {ver_str}\n\n"
            for name, data in found_tables:
                comment = f" — {data['comment']}" if data['comment'] else ""
                result += f"Table: {name}{comment}\n"
                for col in data['columns']:
                    f_str = f", {', '.join(col['flags'])}" if col['flags'] else ""
                    c_comment = f" — {col['comment']}" if col['comment'] else ""
                    result += f"- {col['name']} ({col['type']}{f_str}){c_comment}\n"
                result += "\n"

            self.txt_output.delete("1.0", tk.END)
            self.txt_output.insert("1.0", result)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to fetch data:\n{str(e)}")
        finally:
            self.root.config(cursor="")

    def copy_to_clipboard(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.txt_output.get("1.0", tk.END))
        messagebox.showinfo("Info", "Copied to clipboard")

if __name__ == "__main__":
    root = tk.Tk()
    app = DBContextApp(root)
    root.mainloop()