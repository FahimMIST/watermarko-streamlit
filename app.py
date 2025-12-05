import streamlit as st
from datetime import datetime
import fitz  # PyMuPDF

from watermark import WatermarkStyle, apply_watermark


st.set_page_config(
    page_title="Watermarko – PDF Watermark Generator",
    page_icon="💧",
    layout="wide",
)

# ---- Header ----
st.title("💧 Watermarko")
st.markdown(
    "Add clean, professional text watermarks to your PDFs in just a few clicks."
)
st.markdown(
    "1. **Upload** your PDF\n"
    "2. **Customize** the watermark text and style\n"
    "3. **Download** the watermarked file"
)

# ---- Sidebar info ----
with st.sidebar:
    st.markdown("### About Watermarko")
    st.write(
        "This simple tool helps you quickly add text watermarks to your PDF files. "
        "You can adjust the text, color, opacity, spacing, and rotation, and even "
        "define different styles for individual pages using JSON overrides."
    )
    st.markdown("---")
    st.caption("Tip: Start with the basic settings. Advanced JSON overrides are optional.")

# ---- Layout: upload on the left, settings on the right ----
upload_col, settings_col = st.columns([1, 2])

with upload_col:
    st.markdown("### Step 1 · Upload your PDF")
    uploaded_file = st.file_uploader("Choose a PDF file", type=["pdf"], help="Maximum size depends on your hosting plan.")
    if uploaded_file is not None:
        st.success(f"Loaded file: {uploaded_file.name}")
    else:
        st.info("No file selected yet.")

with settings_col:
    st.markdown("### Step 2 · Customize watermark style")

    # ---- Global style controls ----
    with st.expander("Basic watermark style (recommended)", expanded=True):
        col1, col2 = st.columns(2)

        with col1:
            text = st.text_input(
                "Watermark text",
                value="CONFIDENTIAL",
                help="This text will be repeated across each page.",
            )
            font_size = st.slider(
                "Font size",
                min_value=10,
                max_value=100,
                value=40,
                help="Larger font sizes make the watermark more prominent.",
            )
            angle = st.slider(
                "Rotation (degrees)",
                min_value=-360,
                max_value=360,
                value=45,
                help="Rotate the watermark clockwise or counterclockwise.",
            )
            opacity = st.slider(
                "Opacity",
                min_value=0.05,
                max_value=0.9,
                value=0.15,
                step=0.05,
                help="Lower values are lighter and less distracting.",
            )

        with col2:
            gap_x = st.number_input(
                "Horizontal gap between repeats (points)",
                min_value=20.0,
                max_value=400.0,
                value=120.0,
                help="Controls how often the watermark text is repeated horizontally.",
            )
            gap_y = st.number_input(
                "Vertical gap between repeats (points)",
                min_value=20.0,
                max_value=400.0,
                value=120.0,
                help="Controls how often the watermark text is repeated vertically.",
            )
            color_hex = st.color_picker(
                "Text color",
                value="#000000",
                help="Pick any watermark color.",
            )

        st.markdown("**Margins (points)** – Adjust if your watermark overlaps headers/footers.")
        mcol1, mcol2, mcol3, mcol4 = st.columns(4)
        with mcol1:
            margin_left = st.number_input(
                "Left",
                min_value=0.0,
                value=40.0,
            )
        with mcol2:
            margin_right = st.number_input(
                "Right",
                min_value=0.0,
                value=40.0,
            )
        with mcol3:
            margin_top = st.number_input(
                "Top",
                min_value=0.0,
                value=40.0,
            )
        with mcol4:
            margin_bottom = st.number_input(
                "Bottom",
                min_value=0.0,
                value=40.0,
            )

# Create the global style object from the basic settings
global_style = WatermarkStyle(
    text=text,
    font_size=int(font_size),
    angle=float(angle),
    opacity=float(opacity),
    gap_x=float(gap_x),
    gap_y=float(gap_y),
    margin_left=float(margin_left),
    margin_right=float(margin_right),
    margin_top=float(margin_top),
    margin_bottom=float(margin_bottom),
    color_hex=color_hex,
)

# ---- Per-page JSON overrides ----
st.markdown("### Advanced (optional) · Per-page styles")
with st.expander("Define per-page JSON overrides", expanded=False):
    st.write(
        "You can override styles for specific pages using JSON. This is useful if, for example, "
        "you want a bold red \"DRAFT\" watermark on page 1, and a lighter watermark on the rest.\n\n"
        "- Keys are page numbers as strings: \"1\", \"2\", \"3\" ...\n"
        "- Use \"default\" to override all pages.\n\n"
        "**Example:**\n"
        "```json\n"
        "{\n"
        "  \"default\": { \"opacity\": 0.1 },\n"
        "  \"1\": { \"text\": \"DRAFT\", \"color_hex\": \"#FF0000\" },\n"
        "  \"3\": { \"opacity\": 0.25 }\n"
        "}\n"
        "```"
    )
    overrides_json = st.text_area("Overrides JSON", height=180, placeholder="Leave empty if you don't need per-page customization.")

error_placeholder = st.empty()
result_placeholder = st.empty()

# ---- Step 3: Generate & download ----
st.markdown("### Step 3 · Generate & download")

if uploaded_file is None:
    st.info("Upload a PDF in Step 1 to enable watermarking.")
else:
    generate_col, _ = st.columns([1, 3])
    with generate_col:
        if st.button("Generate watermarked PDF", type="primary"):
            pdf_bytes = uploaded_file.read()

            try:
                out_bytes = apply_watermark(
                    pdf_bytes=pdf_bytes,
                    global_style=global_style,
                    overrides_json=overrides_json,
                )
            except Exception as e:
                error_placeholder.error(f"Error generating watermark: {e}")
            else:
                error_placeholder.empty()
                base_name = uploaded_file.name.rsplit(".", 1)[0]
                out_name = f"{base_name}_watermarked_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

                result_placeholder.success("✅ Watermark applied successfully! Preview it below or download the file.")
                # Preview: render the first page as an image using PyMuPDF
                try:
                    doc = fitz.open(stream=out_bytes, filetype="pdf")
                    page = doc.load_page(0)  # first page
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # scale for better quality
                    img_bytes = pix.tobytes("png")
                    st.markdown("### Preview (first page)")
                    st.image(img_bytes, width="stretch")
                except Exception as preview_err:
                    st.warning(f"Could not render preview, but the PDF is ready to download. Details: {preview_err}")
                st.download_button(
                    label="⬇️ Download watermarked PDF",
                    data=out_bytes,
                    file_name=out_name,
                    mime="application/pdf",
                )