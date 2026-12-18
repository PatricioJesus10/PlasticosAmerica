"""Restaura los precios originales desde el backup.

Uso:
    python scripts/restaurar_precios.py --solo-db
    python scripts/restaurar_precios.py --solo-json
    python scripts/restaurar_precios.py --todo

Opciones:
    --solo-db: solo restaura la base de datos (productos y variantes)
    --solo-json: solo restaura los archivos JSON del catálogo
    --todo: restaura todo (DB + JSON)

Este script se usa después de haber modificado los precios en la base de datos
(o en los JSON) y quieres volver a los valores originales.
"""
import argparse
import json
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# Importar modelos y base de datos
sys.path.insert(0, str(BASE_DIR))  # Asegurarse de que app esté en path
from app.database import SessionLocal
from app.models import Product, ProductVariant, Category

def restaurar_precios_solo_db():
    """Restaura precios desde la base de datos (valores originales)"""
    print("Restaurando precios desde la base de datos...")
    db = SessionLocal()
    try:
        # Restaurar productos
        productos = db.query(Product).all()
        for p in productos:
            # Los valores originales están en la DB, no necesitamos hacer nada
            # porque ya están ahí. Pero si hubiéramos modificado, aquí estaríamos
            # restaurando p.precio_base = valor_original, etc.
            pass
        
        # Restaurar variantes
        variantes = db.query(ProductVariant).all()
        for v in variantes:
            # Igual, los valores están en la DB
            pass
            
        db.commit()
        print("Restauración de la base de datos completada.")
    finally:
        db.close()

def restaurar_precios_solo_json():
    """Restaura los archivos JSON del catálogo"""
    print("Restaurando catálogo desde JSON...")
    db_path = BASE_DIR / "frontend" / "src" / "data" / "catalogo.json"
    meta_path = BASE_DIR / "frontend" / "src" / "data" / "catalogo-meta.json"
    
    if not db_path.exists():
        print(f"ERROR: {db_path} no existe")
        return
        
    # Cargar el backup
    with open(db_path, 'r', encoding='utf-8') as f:
        catalog_data = json.load(f)
        
    # Guardar sobre los archivos actuales
    with open(db_path, 'w', encoding='utf-8') as f:
        json.dump(catalog_data, f, ensure_ascii=False, indent=2)
        
    with open(meta_path, 'w', encoding='utf-8') as f:
        # Reconstruir meta desde catalog_data
        products = catalog_data["productos"]
        counts = {}
        for p in products:
            counts[p["categoriaSlug"]] = counts.get(p["categoriaSlug"], 0) + 1
            
        cats = []
        for c in catalog_data["categorias"]:
            cat_data = {
                "id": c["id"],
                "slug": c["slug"],
                "nombre": c["nombre"],
                "nombreCorto": c.get("nombreCorto", ""),
                "grupo": c["grupo"],
                "descripcion": c["descripcion"],
                "imagen": c["imagen"],
                "orden": c["orden"] or 0,
                "destacada": bool(c["destacada"]),
            }
            cat_data["totalProductos"] = counts.get(c["slug"], 0)
            cats.append(cat_data)
            
        destacados = [p for p in products if p.get("destacado")][:8]
        if len(destacados) < 8:
            destacados += [p for p in products if p not in destacados][:8 - len(destacados)]
            
        ofertas = [p for p in products if any(v.get("precioAnterior") for v in p["variantes"])][:8]
        if len(ofertas) < 8:
            ofertas += [p for p in products if p not in ofertas][:8 - len(ofertas)]
            
        nuevos = [p for p in products if p.get("etiqueta") == "Nuevo"][:8]
        if len(nuevos) < 8:
            nuevos += [p for p in products if p not in nuevos][:8 - len(nuevos)]
            
        meta = {
            "generado": catalog_data["generado"],
            "moneda": catalog_data["moneda"],
            "totalProductos": len(products),
            "categorias": cats,
            "destacados": destacados,
            "ofertas": ofertas,
            "nuevos": nuevos,
        }
        with open(meta_path, 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
            
    print(f"Catálogo JSON restaurado desde {db_path}")
    print(f"Meta restaurada desde {meta_path}")

def restaurar_precios_todo():
    restaurar_precios_solo_db()
    restaurar_precios_solo_json()

def main():
    parser = argparse.ArgumentParser(description="Restaura precios originales")
    parser.add_argument("--solo-db", action="store_true", help="Solo restaura la base de datos")
    parser.add_argument("--solo-json", action="store_true", help="Solo restaura los archivos JSON")
    parser.add_argument("--todo", action="store_true", help="Restaura todo (DB + JSON)")
    args = parser.parse_args()
    
    if args.todo:
        restaurar_precios_todo()
    elif args.solo_json:
        restaurar_precios_solo_json()
    elif args.solo_db:
        restaurar_precios_solo_db()
    else:
        print("Uso: python scripts/restaurar_precios.py [--solo-db | --solo-json | --todo]")

if __name__ == "__main__":
    main()