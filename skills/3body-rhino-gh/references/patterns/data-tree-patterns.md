# Data Tree Patterns

## Intent

Solve the most common data tree problems in Grasshopper through
reusable patterns. Each pattern shows the problem, the tree manipulation
needed, and the GHPython equivalent.

---

## Pattern 1: Match Lists of Different Lengths

**Problem:** Two inputs have different item counts. GH repeats or truncates.

**GH solution:** Right-click component > set matching to Longest List.

**GHPython:**
```python
# inputs: list_a (List), list_b (List)
# outputs: paired

if list_a is None or list_b is None:
    paired = None
else:
    max_len = max(len(list_a), len(list_b))
    paired = []
    for i in range(max_len):
        a = list_a[min(i, len(list_a) - 1)]
        b = list_b[min(i, len(list_b) - 1)]
        paired.append((a, b))
```

---

## Pattern 2: Graft to Force One-to-One Pairing

**Problem:** You have a flat list and a tree. You need each list item
to pair with exactly one branch.

**GH solution:** Graft the flat list input.

**GHPython (tree output):**
```python
import Grasshopper.Kernel.Data as ghd
import Grasshopper.Kernel.Types as ght

# inputs: items (List)
# outputs: tree (DataTree)

if items is None:
    tree = None
else:
    from Grasshopper import DataTree
    tree = DataTree[object]()
    for i, item in enumerate(items):
        path = ghd.GH_Path(i)
        tree.Add(item, path)
```

---

## Pattern 3: Flatten Trees for Global Operations

**Problem:** You need total count, bounding box, or sorting across all branches.

**GH solution:** Flatten before the operation component.

**GHPython:**
```python
# inputs: tree_data (Tree access)
# outputs: flat_list, count

if tree_data is None:
    flat_list = None
    count = 0
else:
    # tree_data comes in as nested list when access=Tree
    flat_list = []
    for branch in tree_data.Branches:
        flat_list.extend(branch)
    count = len(flat_list)
```

---

## Pattern 4: Transpose a Grid (Flip Matrix)

**Problem:** Grid is organized row-by-row but you need column-by-column.

**GH solution:** Flip Matrix component.

**GHPython:**
```python
# inputs: grid (nested list — tree with branches as rows)
# outputs: transposed

if grid is None:
    transposed = None
else:
    branches = list(grid.Branches)
    if not branches:
        transposed = None
    else:
        row_count = len(branches)
        col_count = max(len(b) for b in branches)

        from Grasshopper import DataTree
        from Grasshopper.Kernel.Data import GH_Path

        transposed = DataTree[object]()
        for j in range(col_count):
            path = GH_Path(j)
            for i in range(row_count):
                if j < len(branches[i]):
                    transposed.Add(branches[i][j], path)
```

---

## Pattern 5: Path Mapper for Custom Reorganization

**Problem:** Need to reorganize which items belong to which branch.

**GH solution:** Path Mapper component with source/target masks.

Common masks:
| Source | Target | Effect |
|--------|--------|--------|
| `{A;B}` | `{B;A}` | Transpose (swap indices) |
| `{A;B}` | `{A}` | Flatten second level |
| `{A;B}` | `{A*2+B}` | Merge pairs of branches |

---

## Pattern 6: Dispatch by Condition

**Problem:** Split items into two groups based on a condition (e.g., area threshold).

**GH solution:** Dispatch component with Boolean pattern.

**GHPython:**
```python
# inputs: items (List), condition (Boolean, List)
# outputs: true_items, false_items

if items is None or condition is None:
    true_items = false_items = None
else:
    true_items = []
    false_items = []
    for item, cond in zip(items, condition):
        if cond:
            true_items.append(item)
        else:
            false_items.append(item)
```

---

## Pattern 7: Safe List Access (Wrap/Cycle)

**Problem:** Accessing list index that might be out of range.

**GH solution:** List Item with Wrap = True.

**GHPython:**
```python
# inputs: items (List), index (Integer, Item)
# outputs: result

if items is None or len(items) == 0:
    result = None
else:
    result = items[int(index) % len(items)]
```

---

## Debugging Data Trees

When stuck, always check:
1. **Param Viewer** on both sides of a problem wire — compare path structures
2. **Panel** on each wire — see actual values and counts
3. **Text Tag** in viewport — display branch path at geometry location
4. Trace backward from error to find where tree structures diverge
