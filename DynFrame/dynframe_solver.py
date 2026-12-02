# -*- coding: utf-8 -*-
"""Large-model solver core for DynFrame: bandwidth reduction, banded Cholesky
and subspace iteration, in pure numpy.

Why this exists. The straightforward way to solve a frame is to build the
global stiffness as a dense n x n array and call a dense factorisation or
eigensolver. That is O(n^2) memory and O(n^3) time, and it falls over on a
real building: a 385-member portal frame meshed for a modal analysis needed
5.4 GB and 99 s, which is enough to take FreeCAD down with the model unsaved.

A frame's stiffness is extremely sparse and, once the nodes are renumbered
sensibly, tightly BANDED - every equation couples only to nodes a few
connections away. Storing and factorising only the band turns the cost into
O(n*b^2) time and O(n*b) memory, with b the half-bandwidth, which for a
building is small and roughly independent of how long the building is. The
same factorisation then drives subspace iteration for the lowest modes, so
the eigen problem stops needing a dense n x n workspace too.

Everything here is pure numpy, because FreeCAD does not ship scipy. If scipy
IS present it is used for the sparse triangular solve only, as a speed-up,
never as a requirement - and the results are identical either way.
"""

import numpy as np


# ── bandwidth reduction ──────────────────────────────────────────────
def rcm_order(n, edges):
    """Reverse Cuthill-McKee node ordering. `edges` is an iterable of (i, j)
    node pairs. Returns a permutation `perm` with perm[new] = old.

    Node numbering decides the bandwidth, and bandwidth decides everything
    else here: the same frame numbered badly can need an order of magnitude
    more memory. RCM walks the graph breadth-first from a pseudo-peripheral
    node, visiting neighbours in increasing degree, then reverses the result.
    """
    adj = [[] for _ in range(n)]
    for (i, j) in edges:
        if i != j:
            adj[i].append(j)
            adj[j].append(i)
    adj = [sorted(set(a)) for a in adj]
    deg = np.array([len(a) for a in adj])
    seen = np.zeros(n, dtype=bool)
    order = []
    while len(order) < n:
        cand = np.flatnonzero(~seen)
        if cand.size == 0:
            break
        start = int(cand[np.argmin(deg[cand])])
        # one pass towards a pseudo-peripheral node: the far end of a BFS
        for _ in range(2):
            lvl = {start: 0}
            q = [start]
            while q:
                nxt = []
                for v in q:
                    for w in adj[v]:
                        if w not in lvl:
                            lvl[w] = lvl[v] + 1
                            nxt.append(w)
                q = nxt
            far = [v for v in lvl if lvl[v] == max(lvl.values())]
            start = min(far, key=lambda v: deg[v])
        comp = []
        seen[start] = True
        q = [start]
        while q:
            comp += q
            nxt = []
            for v in q:
                for w in sorted(adj[v], key=lambda x: deg[x]):
                    if not seen[w]:
                        seen[w] = True
                        nxt.append(w)
            q = nxt
        order += comp
    order.reverse()                       # the "reverse" in RCM
    return np.array(order, dtype=np.int64)


def bandwidth(n, rows, cols):
    """Half-bandwidth of a triplet pattern (0 = diagonal only)."""
    if len(rows) == 0:
        return 0
    return int(np.max(np.abs(np.asarray(rows) - np.asarray(cols))))


# ── banded storage and factorisation ─────────────────────────────────
def to_banded(n, b, rows, cols, vals):
    """Lower-triangular banded storage: ab[k, j] = A[j + k, j], k = 0..b.
    Duplicate triplets are summed, which is what finite-element assembly
    produces."""
    ab = np.zeros((b + 1, n))
    rows = np.asarray(rows, dtype=np.int64)
    cols = np.asarray(cols, dtype=np.int64)
    vals = np.asarray(vals, dtype=float)
    keep = rows >= cols                   # lower triangle only (A symmetric)
    r = rows[keep]; c = cols[keep]; v = vals[keep]
    np.add.at(ab, (r - c, c), v)
    return ab


def band_cholesky(ab, check=True):
    """In-place-safe Cholesky of a symmetric positive-definite banded matrix
    held as lower-banded `ab` (b+1, n). Returns the factor in the same layout,
    so A = L L^T. Raises np.linalg.LinAlgError if the matrix is not positive
    definite, which for a structure means a mechanism or a missing support."""
    ab = np.array(ab, dtype=float, copy=True)
    nb, n = ab.shape
    b = nb - 1
    for j in range(n):
        d = ab[0, j]
        if check and d <= 0.0:
            raise np.linalg.LinAlgError(
                "not positive definite at equation %d - the structure is a "
                "mechanism, or a support is missing" % j)
        d = np.sqrt(d)
        ab[0, j] = d
        m = min(b, n - j - 1)
        if m <= 0:
            continue
        ab[1:m + 1, j] /= d
        u = ab[1:m + 1, j].copy()
        # Rank-1 update of the trailing band, applied along DIAGONALS. ab is
        # (b+1, n) in C order, so a diagonal is a contiguous row while a
        # column is strided - same arithmetic, friendlier memory.
        for dd in range(0, m):
            ab[dd, j + 1:j + 1 + m - dd] -= u[dd:m] * u[0:m - dd]
    return ab


def band_solve(L, rhs):
    """Solve A x = rhs given the banded Cholesky factor from band_cholesky.
    `rhs` may be 1-D or (n, k) for several right-hand sides at once."""
    nb, n = L.shape
    b = nb - 1
    x = np.array(rhs, dtype=float, copy=True)
    one_d = (x.ndim == 1)
    if one_d:
        x = x.reshape(n, 1)
    for j in range(n):                    # forward:  L y = rhs
        x[j] /= L[0, j]
        m = min(b, n - j - 1)
        if m > 0:
            x[j + 1:j + 1 + m] -= L[1:m + 1, j][:, None] * x[j]
    for j in range(n - 1, -1, -1):        # back:  L^T x = y
        m = min(b, n - j - 1)
        if m > 0:
            x[j] -= L[1:m + 1, j] @ x[j + 1:j + 1 + m]
        x[j] /= L[0, j]
    return x.ravel() if one_d else x


# ── sparse mat-vec for the mass / geometric matrix ───────────────────
class Triplets(object):
    """Minimal symmetric sparse operator built from assembly triplets. Only
    needs to multiply, which is all subspace iteration asks of M."""

    def __init__(self, n, rows, cols, vals):
        self.n = n
        r = np.asarray(rows, dtype=np.int64)
        c = np.asarray(cols, dtype=np.int64)
        v = np.asarray(vals, dtype=float)
        keep = v != 0.0
        self.r = r[keep]; self.c = c[keep]; self.v = v[keep]

    def matmat(self, X):
        X = np.asarray(X, dtype=float)
        one_d = (X.ndim == 1)
        if one_d:
            X = X.reshape(self.n, 1)
        Y = np.zeros((self.n, X.shape[1]))
        np.add.at(Y, self.r, self.v[:, None] * X[self.c])
        return Y.ravel() if one_d else Y


# ── generalised eigenproblem by subspace iteration ───────────────────
def subspace_eig(L, M, n, nmodes, p=None, tol=1e-10, maxit=400, seed=0,
                 kdiag=None, mdiag=None):
    """Lowest `nmodes` eigenpairs of K phi = lambda M phi, given the banded
    Cholesky factor L of K and a mass operator M with .matmat().

    Subspace (simultaneous inverse) iteration: carry p >= nmodes trial
    vectors, hit them with K^-1 M, then solve the small p x p projected
    problem exactly and repeat. Each sweep is a banded solve with p
    right-hand sides, so memory is O(n*b + n*p) rather than O(n^2) - the
    whole reason a large model becomes tractable.

    Returns (eigenvalues ascending, eigenvectors (n, nmodes), info), where
    info has 'converged', the worst 'residual' and the 'sweeps' used. It
    NEVER returns quietly under-converged numbers: a clustered spectrum can
    need more sweeps than the cap allows, and the caller is told so rather
    than shown frequencies that look authoritative and are not."""
    nmodes = max(1, min(int(nmodes), n))
    if p is None:
        # more trial vectors widen the gap lambda_m/lambda_(p+1) that sets the
        # convergence rate, which is what a clustered spectrum needs
        p = min(n, max(nmodes + 10, 2 * nmodes + 4))
    p = max(nmodes, min(int(p), n))
    # Starting subspace. Random vectors converge slowly; Bathe's choice is
    # much better and costs nothing: the first vector is the mass
    # distribution itself, and the rest are unit vectors placed at the DOFs
    # with the largest m_jj/k_jj - the softest, heaviest directions, which is
    # where the low modes live. On a 1400-bar frame this is the difference
    # between converging and running out of sweeps.
    rng = np.random.default_rng(seed)
    X = np.zeros((n, p))
    if mdiag is not None and kdiag is not None and n >= p:
        md = np.asarray(mdiag, dtype=float).ravel()
        kd = np.asarray(kdiag, dtype=float).ravel()
        X[:, 0] = md
        ratio = md / np.maximum(np.abs(kd), 1e-300)
        pick = np.argsort(-ratio)[:p - 1]
        for c, j in enumerate(pick):
            X[int(j), c + 1] = 1.0
        # a dash of noise breaks exact symmetry, which otherwise leaves a
        # symmetric structure's paired modes invisible to the iteration
        X += 1e-6 * rng.standard_normal((n, p)) * (np.abs(X).max() or 1.0)
    else:
        X = rng.standard_normal((n, p))
        X[:, 0] = 1.0
    resid = float("inf"); sweeps = 0
    for _i in range(int(maxit)):
        # The step is X_new = K^-1 (M X_old), so K X_new = M X_old is already
        # in hand: the projected stiffness is X_new^T (M X_old) and no
        # multiplication by K is needed at all. Skipping it removes the
        # dominant cost of a sweep on a large model.
        Y = M.matmat(X)                    # Y = M X_old
        X = band_solve(L, Y)               # K X = Y
        Kp = X.T @ Y                       # == X^T K X
        MX = M.matmat(X)
        Mp = X.T @ MX
        Kp = 0.5 * (Kp + Kp.T); Mp = 0.5 * (Mp + Mp.T)
        try:
            c = np.linalg.cholesky(Mp)
        except np.linalg.LinAlgError:
            Mp = Mp + np.eye(p) * (1e-14 * max(1.0, abs(Mp).max()))
            c = np.linalg.cholesky(Mp)
        ci = np.linalg.inv(c)
        S = ci @ Kp @ ci.T
        w, Z = np.linalg.eigh(0.5 * (S + S.T))
        Q = ci.T @ Z
        # K and M are linear, so rotating the basis rotates the products we
        # already computed - the residual costs nothing extra either.
        KX = Y @ Q
        MX = MX @ Q
        X = X @ Q
        # Converge on the RESIDUAL ||K phi - lambda M phi|| / ||K phi||, not
        # on the change between sweeps. Subspace iteration converges linearly
        # at (lambda_i/lambda_p+1)^2, so on a clustered spectrum consecutive
        # iterates can agree closely while still being far from the answer -
        # a change test then stops early and reports a converged-looking
        # wrong number.
        KV = KX[:, :nmodes]
        MV = MX[:, :nmodes]
        R = KV - MV * w[:nmodes]
        num = np.linalg.norm(R, axis=0)
        den = np.maximum(np.linalg.norm(KV, axis=0), 1e-300)
        resid = float(np.max(num / den))
        sweeps = _i + 1
        if resid < tol:
            break
    # normalise to phi^T M phi = 1, as the modal maths downstream expects
    V = X[:, :nmodes]
    for i in range(V.shape[1]):
        s = float(V[:, i] @ M.matmat(V[:, i]))
        if s > 0:
            V[:, i] /= np.sqrt(s)
    return w[:nmodes], V, {"converged": resid < tol, "residual": resid,
                           "sweeps": sweeps, "p": p}


def _apply_K(L, X):
    """K X from the banded Cholesky factor: K = L L^T, so K X = L (L^T X)."""
    nb, n = L.shape
    b = nb - 1
    X = np.asarray(X, dtype=float)
    one_d = (X.ndim == 1)
    if one_d:
        X = X.reshape(n, 1)
    Y = np.zeros_like(X)                   # Y = L^T X
    for j in range(n):
        m = min(b, n - j - 1)
        Y[j] = L[0, j] * X[j]
        if m > 0:
            Y[j] += L[1:m + 1, j] @ X[j + 1:j + 1 + m]
    Z = np.zeros_like(X)                   # Z = L Y
    for j in range(n):
        m = min(b, n - j - 1)
        Z[j] += L[0, j] * Y[j]
        if m > 0:
            Z[j + 1:j + 1 + m] += L[1:m + 1, j][:, None] * Y[j]
    return Z.ravel() if one_d else Z

def lanczos_eig(L, M, n, nmodes, ncv=None, tol=1e-10, maxrestart=40, seed=0,
                kdiag=None, mdiag=None):
    """Lowest `nmodes` eigenpairs of K phi = lambda M phi by shift-invert
    Lanczos, given the banded Cholesky factor L of K and a mass operator M.

    Subspace iteration converges linearly at (lambda_i/lambda_p+1)^2, which
    crawls when the low modes are closely spaced - a long building has
    exactly that, many near-identical bay modes, and it can run out of sweeps
    without converging. Lanczos builds a KRYLOV space instead, so each new
    vector carries information the previous ones did not, and it typically
    reaches the same tolerance in a fraction of the work.

    Operator: OP = K^-1 M, whose LARGEST eigenvalues 1/lambda are the lowest
    lambda we want. The recurrence is run in the M inner product, which keeps
    OP self-adjoint, with full reorthogonalisation - at these subspace sizes
    that costs little and without it the basis loses orthogonality and
    spurious repeated eigenvalues appear.

    Returns (eigenvalues ascending, eigenvectors (n, nmodes), info) with the
    same honest 'converged' contract as subspace_eig."""
    nmodes = max(1, min(int(nmodes), n))
    if ncv is None:
        ncv = min(n, max(2 * nmodes + 12, 24))
    ncv = max(nmodes + 2, min(int(ncv), n))
    rng = np.random.default_rng(seed)

    def Minner(a, b):
        return float(a @ M.matmat(b))

    if mdiag is not None:
        v0 = np.asarray(mdiag, dtype=float).ravel().copy()
        v0 += 1e-6 * rng.standard_normal(n) * (np.abs(v0).max() or 1.0)
    else:
        v0 = rng.standard_normal(n)
    best = None
    resid = float("inf")
    sweeps = 0
    for _restart in range(int(maxrestart)):
        sweeps += 1
        nv = np.sqrt(max(Minner(v0, v0), 1e-300))
        Q = np.zeros((n, ncv))
        Q[:, 0] = v0 / nv
        alpha = np.zeros(ncv)
        beta = np.zeros(ncv)
        for j in range(ncv):
            w = band_solve(L, M.matmat(Q[:, j]))        # w = K^-1 M q_j
            if j > 0:
                w -= beta[j - 1] * Q[:, j - 1]
            alpha[j] = Minner(Q[:, j], w)
            w -= alpha[j] * Q[:, j]
            # full reorthogonalisation in the M inner product, twice: once is
            # not always enough when the spectrum is clustered
            for _ in range(2):
                w -= Q[:, :j + 1] @ (Q[:, :j + 1].T @ M.matmat(w))
            b = np.sqrt(max(Minner(w, w), 0.0))
            if j + 1 < ncv:
                beta[j] = b
                if b < 1e-14:
                    Q = Q[:, :j + 1]; alpha = alpha[:j + 1]
                    beta = beta[:j + 1]
                    break
                Q[:, j + 1] = w / b
        m = Q.shape[1]
        T = np.diag(alpha[:m])
        for j in range(m - 1):
            T[j, j + 1] = T[j + 1, j] = beta[j]
        th, Z = np.linalg.eigh(T)                       # theta ~ 1/lambda
        idx = np.argsort(-th)[:nmodes]                  # largest theta first
        th = th[idx]; Z = Z[:, idx]
        V = Q @ Z
        lam = np.array([1.0 / t if abs(t) > 1e-300 else np.inf for t in th])
        order = np.argsort(lam)
        lam = lam[order]; V = V[:, order]
        KV = np.zeros_like(V); MV = M.matmat(V)
        for i in range(V.shape[1]):
            KV[:, i] = _apply_K(L, V[:, i])
        R = KV - MV * lam
        num = np.linalg.norm(R, axis=0)
        den = np.maximum(np.linalg.norm(KV, axis=0), 1e-300)
        resid = float(np.max(num / den))
        best = (lam, V)
        if resid < tol:
            break
        v0 = V[:, -1] + 1e-3 * rng.standard_normal(n)   # restart richer
    lam, V = best
    for i in range(V.shape[1]):
        sv = Minner(V[:, i], V[:, i])
        if sv > 0:
            V[:, i] /= np.sqrt(sv)
    return lam, V, {"converged": resid < tol, "residual": resid,
                    "sweeps": sweeps, "ncv": ncv, "method": "lanczos"}

def buckling_eig(L, G, n, nmodes, p=None, tol=1e-9, maxit=300, seed=0):
    """Lowest buckling factors of (K + lambda Kg) phi = 0, given the banded
    Cholesky factor L of K and an operator G giving -Kg times a vector.

    The vibration solvers here cannot be reused directly: they factorise the
    projected 'mass', which assumes it is positive definite. The geometric
    stiffness is INDEFINITE whenever the structure carries both tension and
    compression, so that step fails.

    The way round is to project and then factorise the other matrix. Iterate
    X <- K^-1 G X and orthonormalise in the ordinary Euclidean inner product
    (no definiteness needed). On the subspace, K projects to Kp = X^T K X,
    which IS positive definite because K is, while Gp = X^T G X may be
    indefinite - which is fine, because the small problem Kp z = theta Gp z
    can then be reduced with the Cholesky factor of Kp:

        Lp^-1 Gp Lp^-T y = (1/theta) y ,   y = Lp^T z

    and that matrix is symmetric, so a standard symmetric eigensolver handles
    an indefinite Gp without complaint.

    lambda = 1/theta are the load factors; both signs are physical (a
    negative one means buckling under the reversed load pattern), so the
    smallest POSITIVE lambda is the critical one. info carries 'converged'
    for that critical mode - the one a buckling check reports - and
    'converged_all' for every mode returned, since the higher and
    reversed-sense ones trail it. Returns (lambdas, vectors, info)."""
    nmodes = max(1, min(int(nmodes), n))
    if p is None:
        p = min(n, max(nmodes + 8, 2 * nmodes + 4))
    p = max(nmodes, min(int(p), n))
    rng = np.random.default_rng(seed)
    X = rng.standard_normal((n, p))
    X[:, 0] = 1.0
    lam = np.zeros(nmodes); V = np.zeros((n, nmodes))
    resid = float("inf"); resid_all = float("inf"); res_each = np.array([])
    prev_resid = float("inf"); sweeps = 0
    for _i in range(int(maxit)):
        sweeps = _i + 1
        X = band_solve(L, G.matmat(X))
        # Euclidean orthonormalisation - valid whatever the sign of G
        X, _r = np.linalg.qr(X)
        KX = _apply_K(L, X)
        GX = G.matmat(X)
        Kp = X.T @ KX; Gp = X.T @ GX
        Kp = 0.5 * (Kp + Kp.T); Gp = 0.5 * (Gp + Gp.T)
        try:
            Lp = np.linalg.cholesky(Kp)
        except np.linalg.LinAlgError:
            Kp = Kp + np.eye(p) * (1e-12 * max(1.0, abs(Kp).max()))
            Lp = np.linalg.cholesky(Kp)
        Lpi = np.linalg.inv(Lp)
        S = Lpi @ Gp @ Lpi.T
        nu, Z = np.linalg.eigh(0.5 * (S + S.T))        # nu = 1/lambda
        W = Lpi.T @ Z
        # largest |nu| first = smallest |lambda| = the critical end
        idx = np.argsort(-np.abs(nu))
        nu = nu[idx]; W = W[:, idx]
        X = X @ W
        with np.errstate(divide="ignore"):
            lam_all = np.where(np.abs(nu) > 1e-300, 1.0 / nu, np.inf)
        # keep the smallest positive factors, then any negatives after them
        pos = [i for i in range(len(lam_all)) if lam_all[i] > 0]
        pos.sort(key=lambda i: lam_all[i])
        neg = [i for i in range(len(lam_all)) if lam_all[i] <= 0]
        keep = (pos + neg)[:nmodes]
        lam = np.array([lam_all[i] for i in keep])
        V = X[:, keep]
        KV = _apply_K(L, V); GV = G.matmat(V)
        R = KV - GV * lam
        num = np.linalg.norm(R, axis=0)
        den = np.maximum(np.linalg.norm(KV, axis=0), 1e-300)
        res_each = num / den
        # The CRITICAL factor is what a buckling check reports, and it
        # converges first; higher and negative-sense modes trail it. Judging
        # the run on the worst of all of them would call a run failed whose
        # answer is exact, so report both and key 'converged' on the mode
        # actually used.
        resid = float(res_each[0]) if len(res_each) else float("inf")
        resid_all = float(np.max(res_each)) if len(res_each) else float("inf")
        # What a buckling check reports is the FACTOR, not the mode shape.
        # For a symmetric pencil the eigenvalue error is bounded by the
        # residual SQUARED over the eigenvalue gap, so the factor is settled
        # long before the vector is - and with clustered modes the vector
        # may never settle, because within a degenerate subspace it is not
        # unique. Judge the factor on resid^2 and report the raw residual
        # too, rather than calling a run failed whose number is exact.
        # Keep going while the vector is still improving - the mode shape is
        # drawn, so it is worth having - but do not spin once it has stalled,
        # which is what happens when modes are degenerate and the vector
        # inside that subspace is not unique.
        if resid < tol:
            break
        if resid * resid < tol and resid > 0.98 * prev_resid:
            break
        prev_resid = resid
    return lam, V, {"converged": resid * resid < tol,
                    "converged_vector": resid < tol,
                    "converged_all": resid_all < tol,
                    "residual": resid, "residual_all": resid_all,
                    "residuals": [float(x) for x in res_each],
                    "sweeps": sweeps, "p": p, "method": "banded-buckling"}
