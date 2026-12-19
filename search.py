# attempt to search for logic mechanisms
import itertools
import numpy as np


def rule110(a, b, c):
    """Elementary cellular automata rule 110."""
    return (not a and b) or (b != c)


def inverted(a):
    return np.array([1-e for e in a])


def add_if_new(node, nodes):
    for n in nodes:
        if np.linalg.norm(node - n) < 1e-4:
            return
    nodes.append(node)


nodes = [np.array([0,0,0,0,1,1,1,1]), np.array([0,0,1,1,0,0,1,1]), np.array([0,1,0,1,0,1,0,1])]  # imitial a,b,c
goal = np.array([(a and b) for a,b,c in zip(*nodes)])

max_steps = 2
for step_idx in range(max_steps):
    # add all possible moves from the set of nodes
    for node in nodes[:]:
        add_if_new(inverted(node), nodes)
        add_if_new(node * 2, nodes)
        #add_if_new(node / 2, nodes)
    print(f"Added single-input moves, now {len(nodes)} nodes.")
    for a,b in itertools.combinations(nodes[:], 2):
        add_if_new((a + b) / 2, nodes)
    print(f"Added two-input moves, now {len(nodes)} nodes.")
    # check if the goal has been found
    for node in nodes:
        if np.linalg.norm(node - goal) < 1e-4:
            print(f"Found {node} matching goal {goal}.")
            exit()
    print(f"Goal not found in {step_idx+1} steps. Currently have {len(nodes)} nodes.")




