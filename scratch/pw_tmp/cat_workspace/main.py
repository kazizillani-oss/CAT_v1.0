# Sample Python script in Fatty CAT IDE workspace
import math

def solve_arrhenius(A: float, Ea: float, T: float) -> float:
    R = 8.314
    return A * math.exp(-Ea / (R * T))

if __name__ == '__main__':
    k = solve_arrhenius(1e11, 50000, 300)
    print(f'Arrhenius rate constant k at 300K = {k:.4e} s^-1')
