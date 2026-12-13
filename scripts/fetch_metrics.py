
import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG = "#101426"
CARD = "#1B2340"
BLUE = "#3678F6"
PURPLE = "#8056E8"
WHITE = "#FFFFFF"
MUTED = "#9BA8C7"

platforms = [
    "YouTube", "TikTok", "Instagram", "Facebook",
    "Telegram", "X", "Twitch", "Snapchat",
    "Pinterest", "LinkedIn", "Reddit", "Discord",
    "WhatsApp Business", "Threads", "Spotify",
    "SoundCloud", "Vimeo", "Dailymotion",
    "Medium", "WordPress", "Blogger",
    "Substack", "Kick", "Rumble"
]

class SocialCounter(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("عداد المنصات - Social Counter")
        self.geometry("1100x720")
        self.minsize(850, 600)
        self.configure(fg_color=BG)

        self.connected = {}

        self.create_sidebar()
        self.create_main()

    def create_sidebar(self):
        sidebar = ctk.CTkFrame(
            self, width=220, corner_radius=0,
            fg_color="#151B32"
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        ctk.CTkLabel(
            sidebar,
            text="SOCIAL\nCOUNTER",
            font=("Arial", 25, "bold"),
            text_color=WHITE
        ).pack(pady=(35, 40))

        menu = [
            ("🏠  الرئيسية", self.show_home),
            ("🌐  المنصات", self.show_platforms),
            ("📊  التقارير", self.show_reports),
            ("⚙  الإعدادات", self.show_settings)
        ]

        for title, command in menu:
            ctk.CTkButton(
                sidebar,
                text=title,
                command=command,
                height=48,
                corner_radius=12,
                fg_color="transparent",
                hover_color=CARD,
                anchor="w",
                font=("Arial", 15)
            ).pack(fill="x", padx=15, pady=5)

        ctk.CTkLabel(
            sidebar,
            text="الإصدار 1.0",
            text_color=MUTED
        ).pack(side="bottom", pady=20)

    def create_main(self):
        self.main = ctk.CTkFrame(
            self, fg_color=BG, corner_radius=0
        )
        self.main.pack(side="right", fill="both", expand=True)

        self.show_home()

    def clear_main(self):
        for widget in self.main.winfo_children():
            widget.destroy()

    def header(self, title, subtitle):
        ctk.CTkLabel(
            self.main,
            text=title,
            font=("Arial", 27, "bold"),
            text_color=WHITE
        ).pack(anchor="e", padx=30, pady=(30, 5))

        ctk.CTkLabel(
            self.main,
            text=subtitle,
            font=("Arial", 14),
            text_color=MUTED
        ).pack(anchor="e", padx=30, pady=(0, 25))

    def metric_card(self, parent, title, value, color):
        card = ctk.CTkFrame(
            parent, fg_color=CARD, corner_radius=18
        )
        card.pack(side="right", expand=True, fill="both", padx=8)

        ctk.CTkLabel(
            card, text=title,
            font=("Arial", 14),
            text_color=MUTED
        ).pack(pady=(22, 8))

        ctk.CTkLabel(
            card, text=value,
            font=("Arial", 28, "bold"),
            text_color=color
        ).pack(pady=(0, 22))

    def show_home(self):
        self.clear_main()
        self.header(
            "لوحة التحكم",
            "تابع حساباتك ومنصات التواصل الاجتماعي"
        )

        cards = ctk.CTkFrame(self.main, fg_color="transparent")
        cards.pack(fill="x", padx=22, pady=10)

        self.metric_card(
            cards, "المنصات المتاحة",
            str(len(platforms)), BLUE
        )
        self.metric_card(
            cards, "الحسابات المرتبطة",
            str(len(self.connected)), PURPLE
        )
        self.metric_card(
            cards, "إجمالي المتابعين",
            "—", "#25C99A"
        )

        section = ctk.CTkFrame(
            self.main, fg_color=CARD, corner_radius=18
        )
        section.pack(fill="both", expand=True, padx=30, pady=25)

        ctk.CTkLabel(
            section,
            text="الحسابات المرتبطة",
            font=("Arial", 19, "bold")
        ).pack(anchor="e", padx=20, pady=20)

        if not self.connected:
            ctk.CTkLabel(
                section,
                text="لم تقم بربط أي حساب حتى الآن",
                text_color=MUTED,
                font=("Arial", 16)
            ).pack(pady=45)
        else:
            for name in self.connected:
                ctk.CTkLabel(
                    section,
                    text=f"●  {name}",
                    font=("Arial", 16)
                ).pack(anchor="e", padx=25, pady=8)

    def show_platforms(self):
        self.clear_main()
        self.header(
            "دليل المنصات",
            "اختر المنصة لإضافتها إلى قائمة حساباتك"
        )

        search = ctk.CTkEntry(
            self.main,
            placeholder_text="ابحث عن منصة...",
            height=42,
            justify="right"
        )
        search.pack(fill="x", padx=30, pady=10)

        scroll = ctk.CTkScrollableFrame(
            self.main, fg_color="transparent"
        )
        scroll.pack(fill="both", expand=True, padx=20, pady=10)

        def render(query=""):
            for widget in scroll.winfo_children():
                widget.destroy()

            for name in platforms:
                if query.lower() not in name.lower():
                    continue

                row = ctk.CTkFrame(
                    scroll, fg_color=CARD, corner_radius=12
                )
                row.pack(fill="x", pady=5, padx=5)

                ctk.CTkLabel(
                    row, text=name,
                    font=("Arial", 16, "bold")
                ).pack(side="right", padx=20, pady=15)

                if name in self.connected:
                    button_text = "مضاف ✓"
                    button_color = "#287A62"
                else:
                    button_text = "إضافة"
                    button_color = BLUE

                ctk.CTkButton(
                    row,
                    text=button_text,
                    width=110,
                    fg_color=button_color,
                    command=lambda n=name: self.add_platform(n)
                ).pack(side="left", padx=15, pady=10)

        search.configure(
            command=lambda: render(search.get())
        )
        search.bind("<KeyRelease>", lambda event: render(search.get()))

        render()

    def add_platform(self, name):
        if name in self.connected:
            del self.connected[name]
        else:
            self.connected[name] = True

        self.show_platforms()

    def show_reports(self):
        self.clear_main()
        self.header(
            "التقارير والإحصائيات",
            "ملخص أداء حساباتك على المنصات"
        )

        card = ctk.CTkFrame(
            self.main, fg_color=CARD, corner_radius=18
        )
        card.pack(fill="both", expand=True, padx=30, pady=20)

        ctk.CTkLabel(
            card,
            text="لا توجد بيانات إحصائية حتى الآن",
            font=("Arial", 20, "bold")
        ).pack(pady=70)

        ctk.CTkLabel(
            card,
            text="ستظهر الإحصائيات بعد إعداد الربط الرسمي مع المنصات.",
            text_color=MUTED
        ).pack()

    def show_settings(self):
        self.clear_main()
        self.header(
            "الإعدادات",
            "إدارة التطبيق والتحديثات"
        )

        card = ctk.CTkFrame(
            self.main, fg_color=CARD, corner_radius=18
        )
        card.pack(fill="x", padx=30, pady=20)

        ctk.CTkLabel(
            card,
            text="إعدادات التحديث",
            font=("Arial", 19, "bold")
        ).pack(anchor="e", padx=20, pady=20)

        self.auto_update = ctk.BooleanVar(value=True)

        ctk.CTkCheckBox(
            card,
            text="تفعيل التحديث التلقائي (واجهة تجريبية)",
            variable=self.auto_update,
            font=("Arial", 14)
        ).pack(anchor="e", padx=20, pady=15)

        ctk.CTkLabel(
            card,
            text="التحديث الحقيقي يتطلب ربط API رسمي وخادم آمن.",
            text_color=MUTED
        ).pack(anchor="e", padx=20, pady=20)


if __name__ == "__main__":
    app = SocialCounter()
    app.mainloop()
