import os
import matplotlib.pyplot as plt
from typing import List, Dict, Any, Optional
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import docx
from app.config import settings

logger = settings.setup_logger("exporter", settings.LOG_LEVEL)

class MeetingExporter:
    """Generates professional exports for meeting summaries, action items, transcripts in TXT, Markdown, DOCX, and PDF formats."""
    
    @staticmethod
    def format_duration(seconds: int) -> str:
        """Helper to format duration in HH:MM:SS format."""
        h = seconds // 3600
        m = (seconds % 3600) // 60
        s = seconds % 60
        if h > 0:
            return f"{h}h {m}m {s}s"
        return f"{m}m {s}s"

    @staticmethod
    def generate_speaker_chart(transcript: List[Dict[str, Any]], output_png_path: str) -> bool:
        """Generates a styled speech distribution pie chart for meeting participants using Matplotlib."""
        if not transcript:
            return False
            
        try:
            # Aggregate speech duration by speaker
            speaker_times = {}
            for seg in transcript:
                spk = seg.get("speaker", "Unknown Speaker")
                duration = max(0.0, float(seg.get("end_time", 0.0)) - float(seg.get("start_time", 0.0)))
                speaker_times[spk] = speaker_times.get(spk, 0.0) + duration
                
            # Filter speakers with negligible time
            labels = list(speaker_times.keys())
            sizes = list(speaker_times.values())
            
            total_time = sum(sizes)
            if total_time == 0:
                return False
                
            # Clean layout style
            plt.figure(figsize=(6, 4), facecolor='#ffffff')
            colors_list = ['#4A90E2', '#50E3C2', '#F5A623', '#D0021B', '#9B51E0', '#F8E71C']
            
            plt.pie(
                sizes, 
                labels=labels, 
                autopct=lambda p: '{:.1f}%'.format(p) if p > 2 else '',
                startangle=140, 
                colors=colors_list[:len(labels)],
                textprops={'fontsize': 10, 'color': '#333333'}
            )
            
            plt.title("Speaker Contribution (Speech Duration)", fontsize=12, fontweight='bold', color='#111111', pad=15)
            plt.tight_layout()
            plt.savefig(output_png_path, dpi=150)
            plt.close()
            logger.info("Speaker distribution chart saved: %s", output_png_path)
            return True
        except Exception as e:
            logger.error("Failed to generate speaker chart: %s", e)
            return False

    @classmethod
    def export_to_txt(cls, meeting: Dict[str, Any], filepath: str) -> bool:
        """Generates a plain-text transcription and summary brief."""
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"MEETING TITLE: {meeting.get('title', 'N/A')}\n")
                f.write(f"DATE: {meeting.get('date', 'N/A')}\n")
                f.write(f"DURATION: {cls.format_duration(meeting.get('duration_seconds', 0))}\n")
                f.write(f"PARTICIPANTS: {', '.join(meeting.get('participants', []))}\n")
                f.write("="*60 + "\n\n")
                
                f.write("EXECUTIVE SUMMARY:\n")
                f.write(meeting.get('summary', 'No summary generated.') + "\n\n")
                
                f.write("="*60 + "\n\n")
                f.write("DECISIONS:\n")
                decisions = meeting.get('decisions', [])
                if decisions:
                    for d in decisions:
                        f.write(f"- [{d.get('speaker', 'N/A')}]: {d.get('decision_text', '')}\n")
                else:
                    f.write("No decisions recorded.\n")
                f.write("\n")
                
                f.write("="*60 + "\n\n")
                f.write("ACTION ITEMS:\n")
                action_items = meeting.get('action_items', [])
                if action_items:
                    for item in action_items:
                        f.write(f"- {item.get('task', '')}\n")
                        f.write(f"  Assigned to: {item.get('speaker', 'Unassigned')} | Deadline: {item.get('deadline', 'N/A')} | Priority: {item.get('priority', 'Medium')}\n")
                else:
                    f.write("No action items recorded.\n")
                f.write("\n")
                
                f.write("="*60 + "\n\n")
                f.write("TRANSCRIPT:\n")
                for s in meeting.get('transcript', []):
                    m = int(s.get('start_time', 0.0) // 60)
                    sec = int(s.get('start_time', 0.0) % 60)
                    f.write(f"[{m:02d}:{sec:02d}] {s.get('speaker', 'Unknown')}: {s.get('text', '')}\n")
            logger.info("TXT exported to: %s", filepath)
            return True
        except Exception as e:
            logger.error("Failed to export to TXT: %s", e)
            return False

    @classmethod
    def export_to_markdown(cls, meeting: Dict[str, Any], filepath: str) -> bool:
        """Generates a detailed markdown report with custom layouts and tables."""
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"# Meeting Minutes: {meeting.get('title', 'N/A')}\n\n")
                f.write(f"**Date:** {meeting.get('date', 'N/A')}  \n")
                f.write(f"**Duration:** {cls.format_duration(meeting.get('duration_seconds', 0))}  \n")
                f.write(f"**Participants:** {', '.join(meeting.get('participants', []))}  \n\n")
                
                f.write("## Executive Summary\n")
                f.write(f"{meeting.get('summary', 'No summary generated.')}\n\n")
                
                f.write("## Decisions Taken\n")
                decisions = meeting.get('decisions', [])
                if decisions:
                    for d in decisions:
                        f.write(f"- **{d.get('speaker', 'N/A')}**: {d.get('decision_text', '')}\n")
                else:
                    f.write("No decisions recorded.\n")
                f.write("\n")
                
                f.write("## Action Items\n")
                action_items = meeting.get('action_items', [])
                if action_items:
                    f.write("| Task | Assigned To | Deadline | Priority | Status |\n")
                    f.write("| --- | --- | --- | --- | --- |\n")
                    for item in action_items:
                        f.write(f"| {item.get('task', '')} | {item.get('speaker', 'Unassigned')} | {item.get('deadline', 'N/A')} | {item.get('priority', 'Medium')} | {item.get('status', 'Pending')} |\n")
                else:
                    f.write("No action items recorded.\n")
                f.write("\n")
                
                f.write("## Full Transcript\n")
                for s in meeting.get('transcript', []):
                    m = int(s.get('start_time', 0.0) // 60)
                    sec = int(s.get('start_time', 0.0) % 60)
                    f.write(f"**[{m:02d}:{sec:02d}] {s.get('speaker', 'Unknown')}:** {s.get('text', '')}  \n")
            logger.info("Markdown exported to: %s", filepath)
            return True
        except Exception as e:
            logger.error("Failed to export to Markdown: %s", e)
            return False

    @classmethod
    def export_to_docx(cls, meeting: Dict[str, Any], filepath: str) -> bool:
        """Generates a styled Microsoft Word DOCX document."""
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            doc = docx.Document()
            
            # Title
            title = doc.add_heading(meeting.get('title', 'Meeting Minutes'), level=0)
            title.alignment = 0 # Left align
            
            # Info block
            p_info = doc.add_paragraph()
            p_info.add_run(f"Date: ").bold = True
            p_info.add_run(f"{meeting.get('date', 'N/A')}\n")
            p_info.add_run(f"Duration: ").bold = True
            p_info.add_run(f"{cls.format_duration(meeting.get('duration_seconds', 0))}\n")
            p_info.add_run(f"Participants: ").bold = True
            p_info.add_run(f"{', '.join(meeting.get('participants', []))}\n")
            
            # Summary
            doc.add_heading("Executive Summary", level=1)
            doc.add_paragraph(meeting.get('summary', 'No summary generated.'))
            
            # Decisions
            doc.add_heading("Decisions", level=1)
            decisions = meeting.get('decisions', [])
            if decisions:
                for d in decisions:
                    p = doc.add_paragraph(style='List Bullet')
                    p.add_run(f"[{d.get('speaker', 'N/A')}]: ").bold = True
                    p.add_run(d.get('decision_text', ''))
            else:
                doc.add_paragraph("No decisions recorded.")
                
            # Action Items Table
            doc.add_heading("Action Items", level=1)
            action_items = meeting.get('action_items', [])
            if action_items:
                table = doc.add_table(rows=1, cols=5)
                table.style = 'Light Shading Accent 1'
                
                # Header
                hdr_cells = table.rows[0].cells
                hdr_cells[0].text = 'Task'
                hdr_cells[1].text = 'Assigned To'
                hdr_cells[2].text = 'Deadline'
                hdr_cells[3].text = 'Priority'
                hdr_cells[4].text = 'Status'
                
                for item in action_items:
                    row_cells = table.add_row().cells
                    row_cells[0].text = item.get('task', '')
                    row_cells[1].text = item.get('speaker', 'Unassigned')
                    row_cells[2].text = item.get('deadline', 'N/A')
                    row_cells[3].text = item.get('priority', 'Medium')
                    row_cells[4].text = item.get('status', 'Pending')
            else:
                doc.add_paragraph("No action items recorded.")
                
            # Transcript
            doc.add_heading("Transcript", level=1)
            for s in meeting.get('transcript', []):
                m = int(s.get('start_time', 0.0) // 60)
                sec = int(s.get('start_time', 0.0) % 60)
                p = doc.add_paragraph()
                p.add_run(f"[{m:02d}:{sec:02d}] {s.get('speaker', 'Unknown')}: ").bold = True
                p.add_run(s.get('text', ''))
                
            doc.save(filepath)
            logger.info("DOCX exported to: %s", filepath)
            return True
        except Exception as e:
            logger.error("Failed to export to DOCX: %s", e)
            return False

    @classmethod
    def export_to_pdf(cls, meeting: Dict[str, Any], filepath: str) -> bool:
        """Generates a highly polished, stylized PDF report using ReportLab containing a speaker distribution chart."""
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
            # Setup document geometry (0.75-inch margins)
            doc = SimpleDocTemplate(
                filepath, 
                pagesize=letter,
                rightMargin=54, leftMargin=54, topMargin=54, bottomMargin=54
            )
            
            styles = getSampleStyleSheet()
            
            # Define custom styles
            title_style = ParagraphStyle(
                'PDFTitleStyle',
                parent=styles['Heading1'],
                fontName='Helvetica-Bold',
                fontSize=24,
                leading=28,
                textColor=colors.HexColor('#1E3A8A'),
                spaceAfter=15
            )
            
            h1_style = ParagraphStyle(
                'PDFH1Style',
                parent=styles['Heading2'],
                fontName='Helvetica-Bold',
                fontSize=14,
                leading=18,
                textColor=colors.HexColor('#0F172A'),
                spaceBefore=15,
                spaceAfter=8,
                keepWithNext=True
            )
            
            body_style = ParagraphStyle(
                'PDFBodyStyle',
                parent=styles['BodyText'],
                fontName='Helvetica',
                fontSize=10,
                leading=14,
                textColor=colors.HexColor('#334155'),
                spaceAfter=6
            )
            
            meta_style = ParagraphStyle(
                'PDFMetaStyle',
                parent=styles['BodyText'],
                fontName='Helvetica-Bold',
                fontSize=10,
                leading=14,
                textColor=colors.HexColor('#475569')
            )
            
            table_header_style = ParagraphStyle(
                'PDFTableHeaderStyle',
                fontName='Helvetica-Bold',
                fontSize=9,
                leading=11,
                textColor=colors.white
            )
            
            table_body_style = ParagraphStyle(
                'PDFTableBodyStyle',
                fontName='Helvetica',
                fontSize=9,
                leading=11,
                textColor=colors.HexColor('#1E293B')
            )

            story = []
            
            # Title
            story.append(Paragraph(meeting.get('title', 'Meeting Minutes'), title_style))
            
            # Info box table
            info_data = [
                [Paragraph("Date:", meta_style), Paragraph(meeting.get('date', 'N/A'), body_style)],
                [Paragraph("Duration:", meta_style), Paragraph(cls.format_duration(meeting.get('duration_seconds', 0)), body_style)],
                [Paragraph("Participants:", meta_style), Paragraph(", ".join(meeting.get('participants', [])), body_style)]
            ]
            info_table = Table(info_data, colWidths=[1.2*inch, 5.0*inch])
            info_table.setStyle(TableStyle([
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 4),
                ('TOPPADDING', (0,0), (-1,-1), 4),
            ]))
            story.append(info_table)
            story.append(Spacer(1, 15))
            
            # Executive Summary
            story.append(Paragraph("Executive Summary", h1_style))
            story.append(Paragraph(meeting.get('summary', 'No summary generated.'), body_style))
            story.append(Spacer(1, 10))
            
            # Decisions
            story.append(Paragraph("Decisions", h1_style))
            decisions = meeting.get('decisions', [])
            if decisions:
                for d in decisions:
                    dec_text = f"<b>[{d.get('speaker', 'N/A')}]</b>: {d.get('decision_text', '')}"
                    story.append(Paragraph(dec_text, body_style))
            else:
                story.append(Paragraph("No decisions recorded.", body_style))
            story.append(Spacer(1, 10))
            
            # Action Items
            story.append(Paragraph("Action Items", h1_style))
            action_items = meeting.get('action_items', [])
            if action_items:
                # Table headers: Task, Assigned To, Deadline, Priority, Status
                table_data = [[
                    Paragraph("Task", table_header_style),
                    Paragraph("Assigned To", table_header_style),
                    Paragraph("Deadline", table_header_style),
                    Paragraph("Priority", table_header_style),
                    Paragraph("Status", table_header_style)
                ]]
                
                col_widths = [2.2*inch, 1.2*inch, 1.0*inch, 0.8*inch, 0.8*inch]
                
                for item in action_items:
                    table_data.append([
                        Paragraph(item.get('task', ''), table_body_style),
                        Paragraph(item.get('speaker', 'Unassigned'), table_body_style),
                        Paragraph(item.get('deadline', 'N/A'), table_body_style),
                        Paragraph(item.get('priority', 'Medium'), table_body_style),
                        Paragraph(item.get('status', 'Pending'), table_body_style)
                    ])
                    
                action_table = Table(table_data, colWidths=col_widths)
                action_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E3A8A')),
                    ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
                    ('TOPPADDING', (0,0), (-1,-1), 5),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F8FAFC')])
                ]))
                story.append(action_table)
            else:
                story.append(Paragraph("No action items recorded.", body_style))
            story.append(Spacer(1, 15))
            
            # Add Speaker speech distribution visualization
            chart_path = filepath.replace(".pdf", "_speakers.png")
            if cls.generate_speaker_chart(meeting.get('transcript', []), chart_path):
                story.append(Paragraph("Visual Participation Chart", h1_style))
                story.append(Image(chart_path, width=4.5*inch, height=3.0*inch))
                story.append(Spacer(1, 15))
                # Note: We keep the PNG for reference or let the builder delete it. We'll delete it on cleanup to keep folders tidy
                # Actually, leaving the chart PNG inside meetings/ directory is helpful for history panel or markdown embeds!
            
            # Force Transcript to a new page
            story.append(PageBreak())
            
            # Transcript
            story.append(Paragraph("Full Transcription Log", h1_style))
            for s in meeting.get('transcript', []):
                m = int(s.get('start_time', 0.0) // 60)
                sec = int(s.get('start_time', 0.0) % 60)
                timestamp = f"[{m:02d}:{sec:02d}]"
                
                line_text = f"<font color='#2563EB'><b>{timestamp} {s.get('speaker', 'Unknown')}:</b></font> {s.get('text', '')}"
                story.append(Paragraph(line_text, body_style))
                story.append(Spacer(1, 2))
                
            # Build Document
            doc.build(story)
            logger.info("PDF exported to: %s", filepath)
            
            # Cleanup visual chart PNG to save space unless user wants it
            # For this workspace, we keep it as the prompt mentions "Save every meeting locally"
            return True
        except Exception as e:
            logger.error("Failed to export to PDF: %s", e, exc_info=True)
            return False
