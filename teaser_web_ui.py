#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Teaser Image Generator - Web UI
Simple Flask-based web interface for the teaser generator
"""

from flask import Flask, render_template_string, request, send_file, jsonify
from pathlib import Path
import tempfile
import shutil
from teaser_image_generator_v2 import (
    create_teaser_image, RenderConfig, COLOR_PRESETS, SOCIAL_PRESETS,
    parse_color
)

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# HTML Template
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Teaser Image Generator</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        h1 { font-size: 2em; margin-bottom: 10px; }
        .subtitle { opacity: 0.9; }
        .content { padding: 30px; }
        .form-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 30px;
            margin-bottom: 30px;
        }
        .form-section {
            background: #f8f9fa;
            padding: 20px;
            border-radius: 10px;
        }
        .form-section h3 {
            color: #667eea;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #667eea;
        }
        .form-group {
            margin-bottom: 15px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: 600;
            color: #333;
        }
        input[type="text"],
        input[type="number"],
        input[type="file"],
        select,
        textarea {
            width: 100%;
            padding: 10px;
            border: 2px solid #ddd;
            border-radius: 5px;
            font-size: 14px;
        }
        textarea { min-height: 100px; resize: vertical; }
        input[type="checkbox"] {
            width: auto;
            margin-right: 8px;
        }
        .checkbox-group {
            display: flex;
            align-items: center;
        }
        button {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            padding: 15px 40px;
            border-radius: 10px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.2s;
        }
        button:hover { transform: translateY(-2px); }
        button:disabled {
            opacity: 0.6;
            cursor: not-allowed;
        }
        #result {
            margin-top: 30px;
            text-align: center;
        }
        #result img {
            max-width: 100%;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }
        .loading {
            display: none;
            text-align: center;
            padding: 20px;
        }
        .loading.active { display: block; }
        .spinner {
            border: 4px solid #f3f3f3;
            border-top: 4px solid #667eea;
            border-radius: 50%;
            width: 50px;
            height: 50px;
            animation: spin 1s linear infinite;
            margin: 0 auto;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .preset-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 10px;
        }
        .preset-btn {
            padding: 10px;
            background: white;
            border: 2px solid #ddd;
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.2s;
            text-align: center;
        }
        .preset-btn:hover {
            border-color: #667eea;
            background: #f0f0ff;
        }
        .preset-btn.active {
            border-color: #667eea;
            background: #667eea;
            color: white;
        }
        @media (max-width: 768px) {
            .form-grid { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>🎨 Teaser Image Generator</h1>
            <div class="subtitle">Crea immagini teaser professionali in pochi click</div>
        </header>

        <div class="content">
            <form id="teaserForm" enctype="multipart/form-data">
                <div class="form-grid">
                    <!-- Left Column -->
                    <div>
                        <div class="form-section">
                            <h3>📸 Immagine e Testo</h3>

                            <div class="form-group">
                                <label>Immagine *</label>
                                <input type="file" name="image" accept="image/*" required>
                            </div>

                            <div class="form-group">
                                <label>Testo (una riga per linea)</label>
                                <textarea name="text" placeholder="Titolo\nSottotitolo"></textarea>
                            </div>

                            <div class="form-group">
                                <label>Font</label>
                                <select name="font">
                                    <option value="Montserrat">Montserrat</option>
                                    <option value="Poppins">Poppins</option>
                                    <option value="BebasNeue">Bebas Neue</option>
                                    <option value="PlayfairDisplay">Playfair Display</option>
                                    <option value="Oswald">Oswald</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Peso Font</label>
                                <select name="weight">
                                    <option value="Bold">Bold</option>
                                    <option value="SemiBold">SemiBold</option>
                                    <option value="Regular">Regular</option>
                                    <option value="Light">Light</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Colore Testo</label>
                                <select name="color">
                                    {% for color_name in colors %}
                                    <option value="{{ color_name }}">{{ color_name.title() }}</option>
                                    {% endfor %}
                                </select>
                            </div>
                        </div>

                        <div class="form-section">
                            <h3>📐 Layout</h3>

                            <div class="form-group">
                                <label>Posizione Testo</label>
                                <select name="position">
                                    <option value="top">Top</option>
                                    <option value="center" selected>Center</option>
                                    <option value="bottom">Bottom</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Allineamento</label>
                                <select name="align">
                                    <option value="left">Left</option>
                                    <option value="center" selected>Center</option>
                                    <option value="right">Right</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Dimensione Font</label>
                                <select name="font_size_preset" id="font_size_preset" onchange="toggleCustomFontSize(this)">
                                    <option value="">Auto (12% altezza)</option>
                                    <option value="small">Piccolo (8% altezza)</option>
                                    <option value="medium">Medio (12% altezza)</option>
                                    <option value="large">Grande (18% altezza)</option>
                                    <option value="xlarge">Molto Grande (24% altezza)</option>
                                    <option value="custom">Personalizzato</option>
                                </select>
                            </div>

                            <div class="form-group" id="custom_font_size_group" style="display: none;">
                                <label>Dimensione Personalizzata (px)</label>
                                <input type="number" name="font_size_custom" min="12" max="500" value="80" step="1">
                            </div>

                            <div class="form-group">
                                <label>Preset Social</label>
                                <select name="preset">
                                    <option value="">Nessuno</option>
                                    {% for preset_name in presets %}
                                    <option value="{{ preset_name }}">{{ preset_name }}</option>
                                    {% endfor %}
                                </select>
                            </div>
                        </div>
                    </div>

                    <!-- Right Column -->
                    <div>
                        <div class="form-section">
                            <h3>🎨 Effetti</h3>

                            <div class="form-group">
                                <label>Blur</label>
                                <input type="range" name="blur" min="0" max="50" value="15"
                                       oninput="this.nextElementSibling.textContent = this.value">
                                <span>15</span>
                            </div>

                            <div class="form-group checkbox-group">
                                <input type="checkbox" name="gradient" id="gradient" checked>
                                <label for="gradient">Gradient Blur</label>
                            </div>

                            <div class="form-group">
                                <label>Gradient Mode</label>
                                <select name="gradient_mode">
                                    <option value="vertical">Vertical</option>
                                    <option value="radial">Radial</option>
                                </select>
                            </div>

                            <div class="form-group checkbox-group">
                                <input type="checkbox" name="glow" id="glow">
                                <label for="glow">Text Glow</label>
                            </div>

                            <div class="form-group checkbox-group">
                                <input type="checkbox" name="stroke" id="stroke">
                                <label for="stroke">Text Stroke</label>
                            </div>

                            <div class="form-group">
                                <label>Filtro</label>
                                <select name="filter">
                                    <option value="">Nessuno</option>
                                    <option value="bw">Bianco & Nero</option>
                                    <option value="sepia">Seppia</option>
                                    <option value="vintage">Vintage</option>
                                </select>
                            </div>
                        </div>

                        <div class="form-section">
                            <h3>💧 Watermark</h3>

                            <div class="form-group">
                                <label>Testo Watermark</label>
                                <input type="text" name="watermark" placeholder="© 2024 Brand">
                            </div>

                            <div class="form-group">
                                <label>Logo Watermark</label>
                                <input type="file" name="watermark_logo" accept="image/*">
                            </div>

                            <div class="form-group">
                                <label>Posizione Watermark</label>
                                <select name="wm_position">
                                    <option value="bottom-right">Bottom Right</option>
                                    <option value="bottom-left">Bottom Left</option>
                                    <option value="bottom-center">Bottom Center</option>
                                    <option value="top-right">Top Right</option>
                                    <option value="top-left">Top Left</option>
                                    <option value="center">Center</option>
                                </select>
                            </div>

                            <div class="form-group">
                                <label>Opacità Watermark</label>
                                <input type="range" name="wm_opacity" min="0" max="1" step="0.1" value="0.7"
                                       oninput="this.nextElementSibling.textContent = this.value">
                                <span>0.7</span>
                            </div>
                        </div>
                    </div>
                </div>

                <div style="text-align: center;">
                    <button type="submit">✨ Genera Immagine</button>
                </div>
            </form>

            <div class="loading" id="loading">
                <div class="spinner"></div>
                <p style="margin-top: 15px;">Generazione in corso...</p>
            </div>

            <div id="result"></div>
        </div>
    </div>

    <script>
        document.getElementById('teaserForm').addEventListener('submit', async function(e) {
            e.preventDefault();

            const formData = new FormData(this);
            const loading = document.getElementById('loading');
            const result = document.getElementById('result');
            const submitBtn = this.querySelector('button[type="submit"]');

            // Show loading
            loading.classList.add('active');
            result.innerHTML = '';
            submitBtn.disabled = true;

            try {
                const response = await fetch('/generate', {
                    method: 'POST',
                    body: formData
                });

                if (response.ok) {
                    const blob = await response.blob();
                    const url = URL.createObjectURL(blob);

                    result.innerHTML = `
                        <h3 style="color: #667eea; margin-bottom: 20px;">✅ Immagine Generata!</h3>
                        <img src="${url}" alt="Generated">
                        <div style="margin-top: 20px;">
                            <a href="${url}" download="teaser.jpg"
                               style="display: inline-block; padding: 10px 30px; background: #667eea;
                                      color: white; text-decoration: none; border-radius: 8px;">
                                📥 Scarica Immagine
                            </a>
                        </div>
                    `;
                } else {
                    const error = await response.text();
                    result.innerHTML = `<p style="color: red;">❌ Errore: ${error}</p>`;
                }
            } catch (error) {
                result.innerHTML = `<p style="color: red;">❌ Errore: ${error.message}</p>`;
            } finally {
                loading.classList.remove('active');
                submitBtn.disabled = false;
            }
        });

        function toggleCustomFontSize(select) {
            const customGroup = document.getElementById('custom_font_size_group');
            if (select.value === 'custom') {
                customGroup.style.display = 'block';
            } else {
                customGroup.style.display = 'none';
            }
        }
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(
        HTML_TEMPLATE,
        colors=COLOR_PRESETS.keys(),
        presets=SOCIAL_PRESETS.keys()
    )

@app.route('/generate', methods=['POST'])
def generate():
    try:
        # Create temp directory
        temp_dir = Path(tempfile.mkdtemp())

        # Save uploaded image
        image_file = request.files.get('image')
        if not image_file:
            return "Nessuna immagine caricata", 400

        input_path = temp_dir / "input.jpg"
        image_file.save(input_path)

        # Parse text lines
        text = request.form.get('text', '')
        text_lines = [line.strip() for line in text.split('\n') if line.strip()]

        # Save watermark logo if provided
        wm_logo_path = None
        wm_logo_file = request.files.get('watermark_logo')
        if wm_logo_file and wm_logo_file.filename:
            wm_logo_path = temp_dir / "watermark.png"
            wm_logo_file.save(wm_logo_path)

        # Parse form data
        preset = request.form.get('preset', '')
        size = SOCIAL_PRESETS.get(preset) if preset else None

        # Calculate font size based on preset or custom value
        font_size_override = None
        font_size_percentage = None
        font_size_preset = request.form.get('font_size_preset', '')

        if font_size_preset == 'custom':
            # Use custom pixel value
            font_size_override = int(request.form.get('font_size_custom', 80))
        elif font_size_preset == 'small':
            # 8% of height
            font_size_percentage = 0.08
        elif font_size_preset == 'medium':
            # 12% of height (default)
            font_size_percentage = 0.12
        elif font_size_preset == 'large':
            # 18% of height
            font_size_percentage = 0.18
        elif font_size_preset == 'xlarge':
            # 24% of height
            font_size_percentage = 0.24

        # Build config
        cfg = RenderConfig(
            color=parse_color(request.form.get('color', 'coral')),
            blur=int(request.form.get('blur', 15)),
            gradient='gradient' in request.form,
            gradient_mode=request.form.get('gradient_mode', 'vertical'),
            glow='glow' in request.form,
            stroke='stroke' in request.form,
            watermark=request.form.get('watermark') or None,
            out_format='JPEG',
            quality=95,
            size=size,
            position=request.form.get('position', 'center'),
            align=request.form.get('align', 'center'),
            watermark_logo=str(wm_logo_path) if wm_logo_path else None,
            watermark_position=request.form.get('wm_position', 'bottom-right'),
            watermark_opacity=float(request.form.get('wm_opacity', 0.7)),
            watermark_size=None,
            filter=request.form.get('filter') or None,
            font_size_override=font_size_override,
            font_size_percentage=font_size_percentage,
        )

        # Generate image
        output_path = temp_dir / "output.jpg"
        create_teaser_image(
            input_path=input_path,
            output_path=output_path,
            text_lines=text_lines,
            font_name=request.form.get('font', 'Montserrat'),
            font_weight=request.form.get('weight', 'Bold'),
            cfg=cfg
        )

        # Send file and cleanup
        response = send_file(output_path, mimetype='image/jpeg', as_attachment=False)

        # Cleanup temp files after response
        @response.call_on_close
        def cleanup():
            shutil.rmtree(temp_dir, ignore_errors=True)

        return response

    except Exception as e:
        return str(e), 500

def find_available_port(start_port=5000, max_attempts=10):
    """Find an available port starting from start_port."""
    import socket

    for port in range(start_port, start_port + max_attempts):
        try:
            # Try to bind to the port
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(('0.0.0.0', port))
            sock.close()
            return port
        except OSError:
            continue

    return None

if __name__ == '__main__':
    print("🚀 Starting Teaser Image Generator Web UI...")
    print()

    # Find available port
    port = find_available_port(5000)

    if port is None:
        print("❌ Error: Could not find an available port between 5000-5009")
        print("   Please free up some ports or specify a different port manually.")
        exit(1)

    if port != 5000:
        print(f"⚠️  Port 5000 is in use (possibly AirPlay Receiver on macOS)")
        print(f"✅ Using alternative port: {port}")
        print()

    print(f"📱 Open your browser at: http://localhost:{port}")
    print(f"🌐 Or access from network at: http://0.0.0.0:{port}")
    print()
    print("💡 Tip: On macOS, you can disable AirPlay Receiver in:")
    print("   System Settings > General > AirDrop & Handoff")
    print()
    print("Press Ctrl+C to stop the server")
    print("-" * 60)

    try:
        app.run(debug=True, host='0.0.0.0', port=port)
    except KeyboardInterrupt:
        print("\n👋 Server stopped. Goodbye!")
    except Exception as e:
        print(f"\n❌ Error: {e}")
