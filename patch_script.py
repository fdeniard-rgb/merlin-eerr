import os

file_path = 'generar_dash_analisis.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

old = """            let clickAttr = "";
            let cursorStyle = "";
            if (m.idx >= 24300 && m.idx < 24312) {{ 
               clickAttr = `onclick="openDetails('${{c}}', '${{cName.replace(/'/g, "\\'")}}', ${{m.idx}}, '${{m.label}}')"`;
               cursorStyle = "cursor:pointer; text-decoration: underline dotted #cbd5e1; text-underline-offset: 4px;";
            }}"""

new = """            let clickAttr = "";
            let cursorStyle = "";
            const isSalary = c.endsWith('/01');
            if (m.idx >= 24300 && m.idx < 24312) {{ 
               clickAttr = `onclick="openDetails('${{c}}', '${{cName.replace(/'/g, "\\'")}}', ${{m.idx}}, '${{m.label}}')"`;
               cursorStyle = "cursor:pointer; text-decoration: underline dotted #cbd5e1; text-underline-offset: 4px;";
            }} else if (isSalary && m.idx === 24312) {{ // Jan 2026
               clickAttr = `onclick="openDetails('${{c}}', '${{cName.replace(/'/g, "\\'")}}', ${{m.idx}}, '${{m.label}}')"`;
               cursorStyle = "cursor:pointer; text-decoration: underline dotted #10b981; text-underline-offset: 4px;";
            }}"""

if old in content:
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content.replace(old, new))
    print("Patch applied successfully")
else:
    # Try with different indentation just in case
    print("Exact patch failed, checking normalized...")
    # This is a fallback
    import re
    pattern = re.escape(old).replace(r'            ', r'\s+')
    if re.search(pattern, content):
        print("Found with regex")
    else:
        print("Not even with regex")
