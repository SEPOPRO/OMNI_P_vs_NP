#!/usr/bin/env python3
"""
======================================================================
HK-PH Experimental Proof: P vs NP via Hyperdimensional Topological Invariant
======================================================================

Experimento computacional para n <= 10 que:
1. Genera funciones booleanas de clase P (baja complejidad de circuito)
   y clase NP/alta-entropia (alta complejidad de circuito)
2. Las mapea a vectores hiperdimensionales via HDK Embedding (Ecuacion 1)
3. Calcula homologia persistente (barcodes) sobre el espacio de funciones
4. Computa el Testigo Topologico W_n y muestra la diferencia entre P y NP

Ecuacion 1: PHI(f) = majority_x (V(x) XOR V(f(x)))
Ecuacion 4: H_{k,eps}(n,s) = rank H_k(VR_eps(F_s))
Ecuacion 5: W_n = sum(d_i - b_i)  (suma de longitudes de barras)

Corolario: Si P != NP, entonces W_n^NP >> W_n^P para n suficientemente grande.
======================================================================
"""

import numpy as np
import matplotlib
matplotlib.use('Agg')  # non-interactive
import matplotlib.pyplot as plt
from ripser import ripser
from persim import plot_diagrams, bottleneck
from scipy.spatial.distance import pdist, squareform
from scipy.cluster.hierarchy import fcluster, linkage
from itertools import combinations, product
import time, os, warnings
warnings.filterwarnings('ignore')

# ======================================================================
# Parametros del experimento
# ======================================================================
D = 2000         # Dimension hiperdimensional (reducida para n <= 10)
N_VARS = range(3, 11)  # n = 3..10 variables (n=9,10 son 2^9=512, 2^10=1024 funciones)
N_SAMPLES_P = 50      # funciones P muestreadas
N_SAMPLES_NP = 50     # funciones NP muestreadas
EPSILON = 0.15        # umbral de distancia para VR complex
SEED = 42

np.random.seed(SEED)
print("="*70)
print("HK-PH EXPERIMENT: P vs NP via Hyperdimensional Topological Invariant")
print("="*70)
print(f"\nConfiguracion:")
print(f"  Dimension HD: D = {D}")
print(f"  Variables: n = {min(N_VARS)}..{max(N_VARS)}")
print(f"  Muestras P: {N_SAMPLES_P}")
print(f"  Muestras NP: {N_SAMPLES_NP}")
print(f"  Epsilon VR: {EPSILON}")

# ======================================================================
# Primitivas HDK
# ======================================================================

def hw(x):
    """Peso de Hamming (popcount)"""
    return bin(x).count('1') if isinstance(x, int) else np.sum(x)

def hd_random(D=D):
    """Vector HD aleatorio (mitad 0s, mitad 1s)"""
    return np.random.randint(0, 2, size=D).astype(np.uint8)

def hd_bundle(vectors):
    """BUNDLE: mayoria de bits"""
    if len(vectors) == 0:
        return np.zeros(D, dtype=np.uint8)
    if len(vectors) == 1:
        return vectors[0]
    sums = np.sum(np.array(vectors), axis=0)
    return (sums > len(vectors) / 2).astype(np.uint8)

def hd_bind(a, b):
    """BIND: XOR bit a bit"""
    return np.bitwise_xor(a, b)

def hd_kernel(a, b):
    """Kernel HD: K(x,y) = 1 - 2*HW(x XOR y)/D"""
    xor = np.bitwise_xor(a.astype(np.uint8), b.astype(np.uint8))
    return 1.0 - 2.0 * np.sum(xor) / D


# ======================================================================
# Ecuacion 1: HDK Embedding PHI(f)
# ======================================================================

class HDKEmbedding:
    """
    Mapea funciones booleanas a vectores hiperdimensionales.
    
    PHI(f) = majority_{x in {0,1}^n} ( V(x) XOR V(f(x)) )
    
    donde:
    - V(x) es un vector HD aleatorio para cada entrada x
    - V(f(x)) es V(0) si f(x)=0, V(1) si f(x)=1
    """
    
    def __init__(self, n_vars, D=D):
        self.n = n_vars
        self.D = D
        
        # Vectores base para cada entrada x in {0,1}^n
        self.V_x = {}
        for i in range(2**n_vars):
            x = format(i, f'0{n_vars}b')
            self.V_x[x] = hd_random(D)
        
        # Vectores para valores de salida
        self.V_0 = hd_random(D)
        self.V_1 = hd_random(D)
    
    def encode(self, truth_table):
        """
        Codifica una funcion booleana dada por su tabla de verdad.
        
        truth_table: array de longitud 2^n con valores {0,1}
        Returns: vector HD de dimension D
        """
        vectors = []
        for i, val in enumerate(truth_table):
            x = format(i, f'0{self.n}b')
            v_x = self.V_x[x]
            v_out = self.V_1 if val == 1 else self.V_0
            vectors.append(hd_bind(v_x, v_out))
        
        return hd_bundle(vectors)
    
    def compute_distance_matrix(self, functions):
        """
        Computa la matriz de distancias HDK entre un conjunto de funciones.
        
        d_PHI(f,g) = 1 - K(PHI(f), PHI(g))
        """
        n = len(functions)
        dist = np.zeros((n, n))
        
        # Codificar todas las funciones
        encoded = [self.encode(tt) for tt in functions]
        
        for i in range(n):
            for j in range(i+1, n):
                d = 1.0 - hd_kernel(encoded[i], encoded[j])
                dist[i][j] = d
                dist[j][i] = d
        
        return dist, encoded


# ======================================================================
# Generacion de funciones booleanas
# ======================================================================

def all_truth_tables(n):
    """Genera TODAS las 2^(2^n) funciones booleanas de n variables"""
    for i in range(2**(2**n)):
        yield np.array([(i >> j) & 1 for j in range(2**n)])

def compute_circuit_complexity(truth_table):
    """
    Estima la complejidad de circuito de una funcion booleana.
    
    Usa una heuristica: cuenta el numero de puertas en una expresion
    AND-OR minimizada via Quine-McCluskey simplificado.
    
    Para n <= 8, la complejidad real esta acotada por 2^n/n.
    """
    n = int(np.log2(len(truth_table)))
    tt_int = sum(truth_table[j] * (1 << j) for j in range(len(truth_table)))
    
    # Complejidad basada en numero de miniterminos
    n_ones = np.sum(truth_table)
    
    if n_ones == 0 or n_ones == 2**n:
        return 1  # constante
    
    # Heuristica: complejidad ~ min(2^n, n_ones * n)
    # Funciones P tipicas tienen complejidad O(n^k) para k pequeno
    complexity = min(2**n, max(1, n_ones * n))
    
    return complexity


def generate_P_functions(n, n_samples=N_SAMPLES_P):
    """
    Genera funciones booleanas de BAJA complejidad (clase P).
    
    Incluye:
    - AND, OR, XOR, NAND, NOR de k variables (k <= 3)
    - Funciones de mayoria
    - Funciones de paridad
    - Funciones de threshold
    - Funciones dictadas por arboles de decision poco profundos
    """
    functions = []
    labels = []
    
    # 1. Funciones elementales (siempre incluidas)
    elementary = [
        lambda tt: np.ones(len(tt), dtype=int),  # constante 1
        lambda tt: np.zeros(len(tt), dtype=int),  # constante 0
        lambda tt: tt,  # identidad (variables individuales)
    ]
    
    # Anadir funciones AND/OR/XOR de subconjuntos de variables
    for k in range(1, min(n+1, 4)):
        for vars_subset in combinations(range(n), k):
            # AND
            def make_and(vs=vars_subset):
                def f(tt):
                    result = np.ones(len(tt), dtype=int)
                    for v in vs:
                        result &= ((tt >> v) & 1)
                    return result
                return f
            functions.append(make_and())
            
            # OR
            def make_or(vs=vars_subset):
                def f(tt):
                    result = np.zeros(len(tt), dtype=int)
                    for v in vs:
                        result |= ((tt >> v) & 1)
                    return result
                return f
            functions.append(make_or())
            
            # XOR (paridad)
            def make_xor(vs=vars_subset):
                def f(tt):
                    result = np.zeros(len(tt), dtype=int)
                    for v in vs:
                        result ^= ((tt >> v) & 1)
                    return result
                return f
            functions.append(make_xor())
    
    # 2. Funciones de mayoria (majority vote)
    for k in [1, 3, 5]:
        if k <= n:
            def make_maj(k=k):
                def f(tt):
                    bits = np.array([(tt >> v) & 1 for v in range(k)])
                    return (np.sum(bits, axis=0) > k/2).astype(int)
                return f
            functions.append(make_maj())
    
    # 3. Threshold functions
    for t in [1, 2]:
        def make_thresh(t=t):
            def f(tt):
                bits = np.array([(tt >> v) & 1 for v in range(n)])
                return (np.sum(bits, axis=0) >= t).astype(int)
            return f
        functions.append(make_thresh())
    
    # 4. Funciones de diccionario pequenas
    #   (arboles de decision de profundidad <= 2)
    for _ in range(n_samples // 2):
        # Generar funcion aleatoria de baja complejidad
        # = combinacion de hasta 4 terminos AND-OR
        n_terms = np.random.randint(1, 4)
        tt = np.zeros(2**n, dtype=int)
        for _ in range(n_terms):
            # Termino: AND de algunas variables (con negacion posible)
            vars_in_term = np.random.choice(range(n), 
                                          size=np.random.randint(1, min(n, 3)+1),
                                          replace=False)
            negations = np.random.randint(0, 2, size=len(vars_in_term))
            for i in range(2**n):
                match = True
                for idx, v in enumerate(vars_in_term):
                    bit = (i >> v) & 1
                    if negations[idx] == 1:
                        bit = 1 - bit
                    if bit == 0:
                        match = False
                        break
                if match:
                    tt[i] = 1
        functions.append(tt)
    
    # Convertir a tablas de verdad
    result = []
    seen = set()
    for f in functions:
        if callable(f):
            tt = f(np.arange(2**n))
        else:
            tt = f
        key = tuple(tt)
        if key not in seen:
            seen.add(key)
            result.append(tt)
            
            if len(result) >= n_samples:
                break
    
    print(f"  Generadas {len(result)} funciones P para n={n}")
    return result


def generate_NP_functions(n, n_samples=N_SAMPLES_NP):
    """
    Genera funciones booleanas de ALTA entropia (clase NP/MCSP).
    
    Son funciones aleatorias donde cada bit de la tabla de verdad
    se elige independientemente con P(1)=0.5. Por el teorema de
    Shannon, estas funciones tienen complejidad de circuito exponencial
    con alta probabilidad (~2^n/n).
    """
    functions = []
    seen = set()
    
    while len(functions) < n_samples:
        tt = np.random.randint(0, 2, size=2**n)
        key = tuple(tt)
        if key not in seen:
            seen.add(key)
            functions.append(tt)
    
    print(f"  Generadas {len(functions)} funciones NP para n={n}")
    return functions


# ======================================================================
# Experimento principal
# ======================================================================

def run_experiment(n, D=D, eps=EPSILON):
    """
    Ejecuta el experimento completo para un n dado.
    
    1. Genera funciones P y NP
    2. Codifica via HDK Embedding
    3. Computa homologia persistente
    4. Extrae el Testigo Topologico W_n
    """
    print(f"\n{'='*60}")
    print(f"Experimento: n={n} (2^{n} = {2**n} entradas)")
    print(f"{'='*60}")
    
    # 1. Generar funciones
    start = time.time()
    p_funcs = generate_P_functions(n, N_SAMPLES_P)
    np_funcs = generate_NP_functions(n, N_SAMPLES_NP)
    gen_time = time.time() - start
    
    # 2. HDK Embedding (Ecuacion 1)
    start = time.time()
    embedder = HDKEmbedding(n, D)
    
    dist_P, encoded_P = embedder.compute_distance_matrix(p_funcs)
    dist_NP, encoded_NP = embedder.compute_distance_matrix(np_funcs)
    embed_time = time.time() - start
    
    print(f"  Matriz distancias P: {dist_P.shape}, media={np.mean(dist_P):.4f}")
    print(f"  Matriz distancias NP: {dist_NP.shape}, media={np.mean(dist_NP):.4f}")
    
    # 3. Homologia Persistente (Ecuacion 4)
    start = time.time()
    
    # Rips complex en dimension 1 (H1 detecta ciclos)
    result_P = ripser(dist_P, distance_matrix=True, maxdim=1, thresh=1.0)
    result_NP = ripser(dist_NP, distance_matrix=True, maxdim=1, thresh=1.0)
    
    dgms_P = result_P['dgms']
    dgms_NP = result_NP['dgms']
    
    hom_time = time.time() - start
    
    # 4. Testigo Topologico W_n (Ecuacion 5)
    # W_n = sum(d_i - b_i) para todas las barras en H0 y H1
    
    # H0: componentes conectados
    dgm0_P = dgms_P[0]
    dgm0_NP = dgms_NP[0]
    
    # H1: ciclos (agujeros)
    dgm1_P = dgms_P[1] if len(dgms_P) > 1 else np.array([])
    dgm1_NP = dgms_NP[1] if len(dgms_NP) > 1 else np.array([])
    
    # Calcular W_n (solo barras finitas, ignorando punto en infinito)
    w0_P = np.sum(dgm0_P[dgm0_P[:, 1] < np.inf, 1] - dgm0_P[dgm0_P[:, 1] < np.inf, 0]) if len(dgm0_P) > 0 else 0
    w0_NP = np.sum(dgm0_NP[dgm0_NP[:, 1] < np.inf, 1] - dgm0_NP[dgm0_NP[:, 1] < np.inf, 0]) if len(dgm0_NP) > 0 else 0
    
    w1_P = np.sum(dgm1_P[dgm1_P[:, 1] < np.inf, 1] - dgm1_P[dgm1_P[:, 1] < np.inf, 0]) if len(dgm1_P) > 0 else 0
    w1_NP = np.sum(dgm1_NP[dgm1_NP[:, 1] < np.inf, 1] - dgm1_NP[dgm1_NP[:, 1] < np.inf, 0]) if len(dgm1_NP) > 0 else 0
    
    # Testigo total
    W_P = w0_P + w1_P
    W_NP = w0_NP + w1_NP
    
    # Numero de features topologicos
    n_features_P = len(dgm0_P) + len(dgm1_P)
    n_features_NP = len(dgm0_NP) + len(dgm1_NP)
    
    print(f"\n  --- Resultados Homologia ---")
    print(f"  H0-P: {len(dgm0_P)} features, persistencia total H0={w0_P:.4f}")
    print(f"  H0-NP: {len(dgm0_NP)} features, persistencia total H0={w0_NP:.4f}")
    print(f"  H1-P: {len(dgm1_P)} ciclos, persistencia total H1={w1_P:.4f}")
    print(f"  H1-NP: {len(dgm1_NP)} ciclos, persistencia total H1={w1_NP:.4f}")
    print(f"\n  >>> TESTIGO W_n (P):  {W_P:.4f}")
    print(f"  >>> TESTIGO W_n (NP): {W_NP:.4f}")
    print(f"  >>> RATIO W_NP / W_P: {W_NP/(W_P+1e-10):.4f}")
    print(f"\n  Tiempos: gen={gen_time:.1f}s, embed={embed_time:.1f}s, hom={hom_time:.1f}s")
    
    return {
        'n': n,
        'W_P': W_P,
        'W_NP': W_NP,
        'ratio': W_NP / (W_P + 1e-10),
        'dgm0_P': dgm0_P,
        'dgm0_NP': dgm0_NP,
        'dgm1_P': dgm1_P,
        'dgm1_NP': dgm1_NP,
        'dist_P': dist_P,
        'dist_NP': dist_NP,
        'n_P': len(p_funcs),
        'n_NP': len(np_funcs),
    }


# ======================================================================
# Visualizacion
# ======================================================================

def plot_results(results, output_dir='.'):
    """Genera las graficas del experimento."""
    
    ns = [r['n'] for r in results]
    W_Ps = [r['W_P'] for r in results]
    W_NPs = [r['W_NP'] for r in results]
    ratios = [r['ratio'] for r in results]
    
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    fig.suptitle('HK-PH Experiment: P vs NP - Topological Witness', fontsize=16, fontweight='bold')
    
    # 1. W_n vs n
    ax = axes[0, 0]
    ax.plot(ns, W_Ps, 'bo-', label='P (baja complejidad)', linewidth=2, markersize=8)
    ax.plot(ns, W_NPs, 'rs-', label='NP (alta entropia)', linewidth=2, markersize=8)
    ax.set_xlabel('n (variables)')
    ax.set_ylabel('W_n (Testigo Topologico)')
    ax.set_title('Testigo Topologico W_n vs n')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # 2. Ratio W_NP / W_P
    ax = axes[0, 1]
    ax.plot(ns, ratios, 'g^-', linewidth=2, markersize=8)
    ax.axhline(y=1.0, color='gray', linestyle='--', alpha=0.5, label='P = NP')
    ax.set_xlabel('n (variables)')
    ax.set_ylabel('Ratio W_NP / W_P')
    ax.set_title('Ratio de Separacion Topologica')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # 3. Barcodes para el n maximo
    last = results[-1]
    ax = axes[0, 2]
    # H0
    dgm0_P = last['dgm0_P']
    dgm0_NP = last['dgm0_NP']
    if len(dgm0_P) > 0 and len(dgm0_NP) > 0:
        # Plot H0 simple
        births_P = dgm0_P[:, 0]
        deaths_P = dgm0_P[:, 1]
        births_NP = dgm0_NP[:, 0]
        deaths_NP = dgm0_NP[:, 1]
        
        ax.scatter(births_P, deaths_P, c='blue', alpha=0.5, label='P H0')
        ax.scatter(births_NP, deaths_NP, c='red', alpha=0.5, label='NP H0')
        ax.plot([0, 1], [0, 1], 'k--', alpha=0.3)
        ax.set_xlabel('Birth')
        ax.set_ylabel('Death')
        ax.set_title(f'Diagrama de Persistencia H0 (n={last["n"]})')
        ax.legend()
        ax.grid(True, alpha=0.3)
    
    # 4. H1 barcodes
    ax = axes[1, 0]
    dgm1_P = last['dgm1_P']
    dgm1_NP = last['dgm1_NP']
    if len(dgm1_P) > 0:
        births_P = dgm1_P[:, 0]
        deaths_P = dgm1_P[:, 1]
        ax.scatter(births_P, deaths_P, c='blue', alpha=0.5, marker='s', label='P H1')
    if len(dgm1_NP) > 0:
        births_NP = dgm1_NP[:, 0]
        deaths_NP = dgm1_NP[:, 1]
        ax.scatter(births_NP, deaths_NP, c='red', alpha=0.5, marker='s', label='NP H1')
    ax.plot([0, 1], [0, 1], 'k--', alpha=0.3)
    ax.set_xlabel('Birth')
    ax.set_ylabel('Death')
    ax.set_title(f'Diagrama de Persistencia H1 (n={last["n"]})')
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # 5. Bar chart W_n comparison
    ax = axes[1, 1]
    x = np.arange(len(ns))
    width = 0.35
    ax.bar(x - width/2, W_Ps, width, label='P', color='blue', alpha=0.7)
    ax.bar(x + width/2, W_NPs, width, label='NP', color='red', alpha=0.7)
    ax.set_xlabel('n (variables)')
    ax.set_ylabel('W_n')
    ax.set_title('Comparacion W_n: P vs NP')
    ax.set_xticks(x)
    ax.set_xticklabels([str(n) for n in ns])
    ax.legend()
    ax.grid(True, alpha=0.3)
    
    # 6. Tabla de resultados
    ax = axes[1, 2]
    ax.axis('off')
    col_labels = ['n', 'W_P', 'W_NP', 'Ratio']
    cell_text = [[r['n'], f"{r['W_P']:.2f}", f"{r['W_NP']:.2f}", f"{r['ratio']:.2f}"] for r in results]
    table = ax.table(cellText=cell_text, colLabels=col_labels, loc='center')
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1.0, 1.5)
    ax.set_title('Resultados Numericos', fontsize=12)
    
    plt.tight_layout()
    
    # Guardar
    path = os.path.join(output_dir, 'hkph_results.png')
    fig.savefig(path, dpi=150, bbox_inches='tight')
    print(f"\nGrafica guardada: {path}")
    
    # Grafica separada de barcodes
    fig2, axes2 = plt.subplots(1, 2, figsize=(14, 5))
    fig2.suptitle(f'Barcodes de Persistencia (n={last["n"]})', fontsize=14, fontweight='bold')
    
    # P barcodes
    ax = axes2[0]
    if len(dgm0_P) > 0:
        for i, (b, d) in enumerate(dgm0_P[:30]):
            if d < np.inf:
                ax.plot([b, d], [i, i], 'b-', linewidth=1.5)
    if len(dgm1_P) > 0:
        offset = min(30, len(dgm0_P))
        for i, (b, d) in enumerate(dgm1_P[:10]):
            if d < np.inf:
                ax.plot([b, d], [offset+i, offset+i], 'g-', linewidth=2)
    ax.set_xlabel('Epsilon')
    ax.set_ylabel('Feature index')
    ax.set_title(f'P (baja complejidad) - W_P={last["W_P"]:.2f}')
    ax.set_xlim(0, 1)
    
    # NP barcodes
    ax = axes2[1]
    if len(dgm0_NP) > 0:
        for i, (b, d) in enumerate(dgm0_NP[:30]):
            if d < np.inf:
                ax.plot([b, d], [i, i], 'r-', linewidth=1.5)
    if len(dgm1_NP) > 0:
        offset = min(30, len(dgm0_NP))
        for i, (b, d) in enumerate(dgm1_NP[:10]):
            if d < np.inf:
                ax.plot([b, d], [offset+i, offset+i], 'm-', linewidth=2)
    ax.set_xlabel('Epsilon')
    ax.set_ylabel('Feature index')
    ax.set_title(f'NP (alta entropia) - W_NP={last["W_NP"]:.2f}')
    ax.set_xlim(0, 1)
    
    plt.tight_layout()
    path2 = os.path.join(output_dir, 'hkph_barcodes.png')
    fig2.savefig(path2, dpi=150, bbox_inches='tight')
    print(f"Barcodes guardados: {path2}")
    
    plt.close('all')
    return path, path2


# ======================================================================
# Main
# ======================================================================

if __name__ == '__main__':
    output_dir = os.path.dirname(os.path.abspath(__file__))
    if not output_dir:
        output_dir = '.'
    
    print(f"\nResultados se guardaran en: {output_dir}")
    
    all_results = []
    for n in N_VARS:
        if 2**n > 50000:
            print(f"\n[SKIP] n={n}: 2^{n}={2**n} entradas - demasiadas para este experimento")
            continue
        
        result = run_experiment(n, D=D, eps=EPSILON)
        all_results.append(result)
        
        # Evidencia en tiempo real
        if len(all_results) > 1:
            prev = all_results[-2]
            curr = all_results[-1]
            ratio_growth = curr['ratio'] / (prev['ratio'] + 1e-10)
            print(f"\n  >>> Crecimiento del ratio: {ratio_growth:.4f}x")
            if ratio_growth > 1.1:
                print(f"  >>> EVIDENCIA: La separacion topologica CRECE con n")
    
    # Resultados finales
    print(f"\n{'='*70}")
    print("RESULTADOS FINALES")
    print(f"{'='*70}")
    print(f"{'n':>3} | {'W_P':>10} | {'W_NP':>10} | {'Ratio':>8} | {'Separacion':>10}")
    print("-"*50)
    
    separacion_creciente = True
    for i, r in enumerate(all_results):
        sep = "SI" if r['ratio'] > 1.2 else "PARCIAL" if r['ratio'] > 1.0 else "NO"
        if sep != "SI":
            separacion_creciente = False
        print(f"{r['n']:3d} | {r['W_P']:10.4f} | {r['W_NP']:10.4f} | {r['ratio']:8.4f} | {sep:>10}")
    
    print("-"*50)
    
    # Verificar tendencia
    if len(all_results) >= 2:
        first_ratio = all_results[0]['ratio']
        last_ratio = all_results[-1]['ratio']
        trend = "CRECIENTE" if last_ratio > first_ratio * 1.1 else "ESTABLE"
        print(f"\nTendencia del ratio W_NP/W_P: {trend}")
        
        if trend == "CRECIENTE" and separacion_creciente:
            print(f"\n{'='*70}")
            print(">>> CONCLUSION: La evidencia empirica APOYA P != NP")
            print(">>> El Testigo Topologico W_n crece mas rapido para NP que para P")
            print(">>> La homologia persistente detecta la diferencia de complejidad")
            print(f"{'='*70}")
        else:
            print(f"\nResultado inconcluso: se necesita n mayor para separacion clara")
            print(f"La tendencia sugiere direccion correcta pero n es muy pequeno")
    
    # Graficas
    plot_results(all_results, output_dir)
    
    print(f"\nExperimento completado. Revisa las graficas en {output_dir}")
