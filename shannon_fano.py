from __future__ import annotations

import json
import math
import os
import struct
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

magic = b"sf01"


def leer_archivo_texto(ruta: str) -> str:
    path = Path(ruta)
    if not path.exists():
        raise FileNotFoundError(f"no se encontro el archivo: {ruta}")
    return path.read_text(encoding="utf-8")


def guardar_texto(ruta: str, texto: str) -> None:
    Path(ruta).write_text(texto, encoding="utf-8")


def calcular_frecuencias(texto: str) -> Dict[str, int]:
    return dict(Counter(texto))


def ordenar_simbolos(frecuencias: Dict[str, int]) -> List[Tuple[str, int]]:
    return sorted(frecuencias.items(), key=lambda x: (-x[1], x[0]))


def dividir_simbolos_balanceado(simbolos: List[Tuple[str, int]]) -> Tuple[List[Tuple[str, int]], List[Tuple[str, int]]]:
    if len(simbolos) <= 1:
        return simbolos, []

    total = sum(freq for _, freq in simbolos)
    mejor_indice = 1
    mejor_diferencia = float("inf")
    suma_izquierda = 0

    for i in range(1, len(simbolos)):
        suma_izquierda += simbolos[i - 1][1]
        suma_derecha = total - suma_izquierda
        diferencia = abs(suma_izquierda - suma_derecha)

        if diferencia < mejor_diferencia:
            mejor_diferencia = diferencia
            mejor_indice = i

    izquierda = simbolos[:mejor_indice]
    derecha = simbolos[mejor_indice:]
    return izquierda, derecha


def generar_codigos_shannon_fano(
    simbolos: List[Tuple[str, int]],
    prefijo: str = "",
    codigos: Dict[str, str] | None = None
) -> Dict[str, str]:
    if codigos is None:
        codigos = {}

    if not simbolos:
        return codigos

    if len(simbolos) == 1:
        simbolo = simbolos[0][0]
        codigos[simbolo] = prefijo if prefijo else "0"
        return codigos

    izquierda, derecha = dividir_simbolos_balanceado(simbolos)

    generar_codigos_shannon_fano(izquierda, prefijo + "0", codigos)
    generar_codigos_shannon_fano(derecha, prefijo + "1", codigos)

    return codigos


def comprimir_texto(texto: str, codigos: Dict[str, str]) -> str:
    return "".join(codigos[caracter] for caracter in texto)


def invertir_codigos(codigos: Dict[str, str]) -> Dict[str, str]:
    return {codigo: simbolo for simbolo, codigo in codigos.items()}


def descomprimir_bits(bits: str, codigos_invertidos: Dict[str, str]) -> str:
    buffer = ""
    resultado = []

    for bit in bits:
        buffer += bit
        if buffer in codigos_invertidos:
            resultado.append(codigos_invertidos[buffer])
            buffer = ""

    if buffer:
        raise ValueError("quedaron bits sin decodificar. el archivo comprimido puede estar danado.")

    return "".join(resultado)


def empaquetar_bits(bits: str) -> Tuple[bytes, int]:
    longitud_real = len(bits)
    if longitud_real == 0:
        return b"", 0

    padding = (8 - (len(bits) % 8)) % 8
    bits_padded = bits + ("0" * padding)

    data = bytearray()
    for i in range(0, len(bits_padded), 8):
        byte = bits_padded[i:i + 8]
        data.append(int(byte, 2))

    return bytes(data), longitud_real


def desempaquetar_bits(data: bytes, longitud_real: int) -> str:
    if not data or longitud_real == 0:
        return ""

    bits = "".join(format(byte, "08b") for byte in data)
    return bits[:longitud_real]


def guardar_archivo_comprimido(
    ruta_salida: str,
    codigos: Dict[str, str],
    bits: str
) -> None:
    data_bytes, bit_length = empaquetar_bits(bits)

    header = {
        "algorithm": "shannon-fano",
        "version": 1,
        "encoding": "utf-8",
        "codes": codigos,
        "bit_length": bit_length
    }

    header_bytes = json.dumps(header, ensure_ascii=False).encode("utf-8")

    with open(ruta_salida, "wb") as f:
        f.write(magic)
        f.write(struct.pack(">i", len(header_bytes)))
        f.write(header_bytes)
        f.write(data_bytes)


def leer_archivo_comprimido(ruta_entrada: str) -> Tuple[Dict[str, str], str]:
    with open(ruta_entrada, "rb") as f:
        magic_leido = f.read(4)
        if magic_leido != magic:
            raise ValueError("el archivo no tiene un formato shannon-fano valido.")

        header_size_bytes = f.read(4)
        if len(header_size_bytes) != 4:
            raise ValueError("encabezado invalido o incompleto.")

        header_size = struct.unpack(">i", header_size_bytes)[0]
        header_bytes = f.read(header_size)
        if len(header_bytes) != header_size:
            raise ValueError("no se pudo leer el encabezado completo.")

        header = json.loads(header_bytes.decode("utf-8"))
        data_bytes = f.read()

    codigos = header["codes"]
    bit_length = header["bit_length"]
    bits = desempaquetar_bits(data_bytes, bit_length)

    return codigos, bits


def calcular_tasa_compresion(texto_original: str, bits_comprimidos: str, ruta_archivo_comprimido: str) -> Dict[str, float]:
    original_bytes = len(texto_original.encode("utf-8"))
    comprimido_teorico_bytes = math.ceil(len(bits_comprimidos) / 8) if bits_comprimidos else 0
    comprimido_real_bytes = os.path.getsize(ruta_archivo_comprimido) if os.path.exists(ruta_archivo_comprimido) else 0

    tasa_teorica = (comprimido_teorico_bytes / original_bytes) if original_bytes > 0 else 0
    tasa_real = (comprimido_real_bytes / original_bytes) if original_bytes > 0 else 0

    reduccion_teorica = (1 - tasa_teorica) * 100 if original_bytes > 0 else 0
    reduccion_real = (1 - tasa_real) * 100 if original_bytes > 0 else 0

    return {
        "original_bytes": original_bytes,
        "comprimido_teorico_bytes": comprimido_teorico_bytes,
        "comprimido_real_bytes": comprimido_real_bytes,
        "tasa_teorica": tasa_teorica,
        "tasa_real": tasa_real,
        "reduccion_teorica": reduccion_teorica,
        "reduccion_real": reduccion_real,
    }


def mostrar_frecuencias(frecuencias: Dict[str, int]) -> None:
    print("\n[1] frecuencias de caracteres:")
    for simbolo, freq in sorted(frecuencias.items(), key=lambda x: (-x[1], x[0])):
        representacion = repr(simbolo)
        print(f"    {representacion}: {freq}")


def mostrar_simbolos_ordenados(simbolos: List[Tuple[str, int]]) -> None:
    print("\n[2] simbolos ordenados por frecuencia:")
    for simbolo, freq in simbolos:
        print(f"    {repr(simbolo)} -> {freq}")


def mostrar_codigos(codigos: Dict[str, str]) -> None:
    print("\n[3] tabla de codigos shannon-fano:")
    for simbolo, codigo in sorted(codigos.items(), key=lambda x: (len(x[1]), x[0])):
        print(f"    {repr(simbolo)} -> {codigo}")


def mostrar_estadisticas(stats: Dict[str, float]) -> None:
    print("\n[4] estadisticas de compresion:")
    print(f"    tamano original: {stats['original_bytes']} bytes")
    print(f"    tamano comprimido teorico (solo bits): {stats['comprimido_teorico_bytes']} bytes")
    print(f"    tamano comprimido real (archivo completo): {stats['comprimido_real_bytes']} bytes")
    print(f"    tasa teorica: {stats['tasa_teorica']:.4f}")
    print(f"    tasa real: {stats['tasa_real']:.4f}")
    print(f"    reduccion teorica: {stats['reduccion_teorica']:.2f}%")
    print(f"    reduccion real: {stats['reduccion_real']:.2f}%")


def comprimir_archivo(ruta_entrada: str, ruta_salida: str, verbose: bool = True) -> None:
    texto = leer_archivo_texto(ruta_entrada)
    if texto == "":
        raise ValueError("el archivo de entrada esta vacio.")

    frecuencias = calcular_frecuencias(texto)
    simbolos_ordenados = ordenar_simbolos(frecuencias)
    codigos = generar_codigos_shannon_fano(simbolos_ordenados)
    bits = comprimir_texto(texto, codigos)

    guardar_archivo_comprimido(ruta_salida, codigos, bits)
    stats = calcular_tasa_compresion(texto, bits, ruta_salida)

    if verbose:
        print("\n========== compresion shannon-fano ==========")
        print(f"archivo original: {ruta_entrada}")
        print(f"archivo comprimido: {ruta_salida}")
        print(f"\ntexto original ({len(texto)} caracteres):")
        print(texto if len(texto) <= 300 else texto[:300] + "\n...[texto truncado]...")

        mostrar_frecuencias(frecuencias)
        mostrar_simbolos_ordenados(simbolos_ordenados)
        mostrar_codigos(codigos)

        print("\n[4] flujo binario comprimido:")
        print(bits if len(bits) <= 300 else bits[:300] + "\n...[bits truncados]...")

        mostrar_estadisticas(stats)

        print("\n[5] explicacion breve del proceso:")
        print("    - se leyo el archivo de texto.")
        print("    - se conto cuantas veces aparece cada caracter.")
        print("    - se ordenaron los simbolos por frecuencia.")
        print("    - se dividieron recursivamente en dos grupos balanceados.")
        print("    - se asignaron prefijos 0 y 1 para construir la tabla de codigos.")
        print("    - se reemplazo cada caracter por su codigo binario.")
        print("    - se empaquetaron los bits y se guardaron en un archivo comprimido.")


def descomprimir_archivo(ruta_entrada: str, ruta_salida: str, verbose: bool = True) -> None:
    codigos, bits = leer_archivo_comprimido(ruta_entrada)
    codigos_invertidos = invertir_codigos(codigos)
    texto = descomprimir_bits(bits, codigos_invertidos)
    guardar_texto(ruta_salida, texto)

    if verbose:
        print("\n========== descompresion shannon-fano ==========")
        print(f"archivo comprimido: {ruta_entrada}")
        print(f"archivo descomprimido: {ruta_salida}")

        mostrar_codigos(codigos)

        print("\n[1] flujo binario leido:")
        print(bits if len(bits) <= 300 else bits[:300] + "\n...[bits truncados]...")

        print("\n[2] texto recuperado:")
        print(texto if len(texto) <= 300 else texto[:300] + "\n...[texto truncado]...")

        print("\n[3] explicacion breve del proceso:")
        print("    - se leyo el archivo comprimido.")
        print("    - se recupero la tabla de codigos desde el encabezado.")
        print("    - se desempaquetaron los bits.")
        print("    - se recorrio el flujo binario hasta identificar cada codigo valido.")
        print("    - se reconstruyo el texto original y se guardo en un archivo.")


def verificar_integridad(ruta_original: str, ruta_reconstruida: str) -> bool:
    texto_original = leer_archivo_texto(ruta_original)
    texto_reconstruido = leer_archivo_texto(ruta_reconstruida)
    return texto_original == texto_reconstruido


def menu_interactivo() -> None:
    while True:
        print("\n==============================")
        print("  shannon-fano - menu")
        print("==============================")
        print("1. comprimir archivo de texto")
        print("2. descomprimir archivo")
        print("3. verificar original vs descomprimido")
        print("4. salir")

        opcion = input("seleccione una opcion: ").strip()

        try:
            if opcion == "1":
                ruta_entrada = input("ruta del archivo de texto original: ").strip()
                ruta_salida = input("ruta del archivo comprimido de salida (ej. comprimido_shannon.sfc): ").strip()
                comprimir_archivo(ruta_entrada, ruta_salida, verbose=True)

            elif opcion == "2":
                ruta_entrada = input("ruta del archivo comprimido: ").strip()
                ruta_salida = input("ruta del archivo de texto descomprimido: ").strip()
                descomprimir_archivo(ruta_entrada, ruta_salida, verbose=True)

            elif opcion == "3":
                ruta_original = input("ruta del archivo original: ").strip()
                ruta_reconstruida = input("ruta del archivo descomprimido: ").strip()

                iguales = verificar_integridad(ruta_original, ruta_reconstruida)
                if iguales:
                    print("\nverificacion exitosa: el texto original y el descomprimido son iguales.")
                else:
                    print("\nverificacion fallida: el texto original y el descomprimido no son iguales.")

            elif opcion == "4":
                print("saliendo del programa...")
                break

            else:
                print("opcion no valida. intente de nuevo.")

        except Exception as e:
            print(f"\nerror: {e}")


def main() -> None:
    if len(sys.argv) == 1:
        menu_interactivo()
        return

    if len(sys.argv) < 4:
        print("uso:")
        print("  python shannon_fano.py compress <archivo_entrada.txt> <archivo_salida.sfc>")
        print("  python shannon_fano.py decompress <archivo_entrada.sfc> <archivo_salida.txt>")
        sys.exit(1)

    comando = sys.argv[1].lower()
    entrada = sys.argv[2]
    salida = sys.argv[3]

    try:
        if comando == "compress":
            comprimir_archivo(entrada, salida, verbose=True)
        elif comando == "decompress":
            descomprimir_archivo(entrada, salida, verbose=True)
        else:
            print(f"comando no reconocido: {comando}")
            print("use 'compress' o 'decompress'.")
            sys.exit(1)

    except Exception as e:
        print(f"error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()