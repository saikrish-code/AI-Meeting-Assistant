import customtkinter as ctk

class AppTheme:
    """Contains styling and color design system configurations for the AI Meeting Assistant GUI."""
    
    # Fonts
    FONT_TITLE = ("Segoe UI Variable Display", 24, "bold")
    FONT_SUBTITLE = ("Segoe UI Variable Display", 16, "bold")
    FONT_HEADER = ("Segoe UI Variable Text", 14, "bold")
    FONT_BODY = ("Segoe UI Variable Text", 12, "normal")
    FONT_BODY_BOLD = ("Segoe UI Variable Text", 12, "bold")
    FONT_MONO = ("Consolas", 11, "normal")
    FONT_SMALL = ("Segoe UI Variable Text", 10, "normal")
    
    # Colors (Pair for Dark / Light mode: ("Dark value", "Light value"))
    COLOR_BG = ("#000000", "#F8FAFC")         # Pure Black, Slate 50
    COLOR_CARD = ("#121212", "#FFFFFF")       # Rich Charcoal/Dark Grey, White
    COLOR_CARD_DARK = ("#18181B", "#F1F5F9")  # Lighter Slate-Grey Card, Slate 100
    
    COLOR_ACCENT = ("#8B5CF6", "#6D28D9")     # Electric Violet (contrasting pop on black), Deep Purple
    COLOR_ACCENT_HOVER = ("#A78BFA", "#5B21B6") # Lighter Violet hover, Vibrant Purple
    
    COLOR_TEXT = ("#FFFFFF", "#0F172A")       # Crisp White, Slate 900
    COLOR_TEXT_MUTED = ("#A1A1AA", "#64748B") # Muted Light Grey, Slate 500
    
    # Status colors
    COLOR_SUCCESS = ("#10B981", "#059669")    # Green 500, Green 600
    COLOR_WARNING = ("#F59E0B", "#D97706")    # Amber 500, Amber 600
    COLOR_DANGER = ("#EF4444", "#DC2626")     # Red 500, Red 600
    
    # Borders
    COLOR_BORDER = ("#27272A", "#E2E8F0")     # Zinc 800 (clean border), Slate 200
    
    @classmethod
    def apply_global_theme(cls):
        """Applies global appearance modes to CustomTkinter."""
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
