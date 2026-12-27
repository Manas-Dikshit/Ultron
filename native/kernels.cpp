// Ultron native computational kernels (pybind11).
// Every function matches the Python/NumPy reference implementation in
// backend/app/core/native.py within documented numerical tolerances.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

// MinGW's C runtime does not expose POSIX strdup by default in C++14.
#if defined(__MINGW32__)
inline char* strdup(const char* s) {
    const std::size_t n = std::strlen(s) + 1;
    char* p = static_cast<char*>(std::malloc(n));
    if (p) std::memcpy(p, s, n);
    return p;
}
#endif

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>

namespace py = pybind11;

namespace {

py::array_t<double> rolling_rms(py::array_t<double, py::array::c_style | py::array::forcecast> x,
                                int window) {
    auto buf = x.unchecked<1>();
    const py::ssize_t n = buf.shape(0);
    if (window <= 0 || window > n) {
        throw std::invalid_argument("Invalid rolling window");
    }
    const py::ssize_t out_n = n - window + 1;
    py::array_t<double> out(out_n);
    auto r = out.mutable_unchecked<1>();
    std::vector<double> cs(static_cast<std::size_t>(n) + 1, 0.0);
    for (py::ssize_t i = 0; i < n; ++i) {
        const double v = buf(i);
        cs[static_cast<std::size_t>(i) + 1] = cs[static_cast<std::size_t>(i)] + v * v;
    }
    const double inv = 1.0 / static_cast<double>(window);
    for (py::ssize_t i = 0; i < out_n; ++i) {
        const double acc = (cs[static_cast<std::size_t>(i + window)]
                            - cs[static_cast<std::size_t>(i)]) * inv;
        r(i) = std::sqrt(std::max(acc, 0.0));
    }
    return out;
}

// Contract matches NumPy x.mean(axis=0): for 2-D (rows, cols), average over rows.
py::array_t<double> column_means(py::array_t<double, py::array::c_style | py::array::forcecast> x) {
    auto buf = x.unchecked<2>();
    const py::ssize_t rows = buf.shape(0), cols = buf.shape(1);
    if (rows == 0) {
        throw std::invalid_argument("Empty array");
    }
    py::array_t<double> out(cols);
    auto r = out.mutable_unchecked<1>();
    for (py::ssize_t j = 0; j < cols; ++j) {
        double acc = 0.0;
        for (py::ssize_t i = 0; i < rows; ++i) {
            acc += buf(i, j);
        }
        r(j) = acc / static_cast<double>(rows);
    }
    return out;
}

double band_power_trapezoid(py::array_t<double, py::array::c_style | py::array::forcecast> f,
                            py::array_t<double, py::array::c_style | py::array::forcecast> psd,
                            double lo, double hi) {
    auto fb = f.unchecked<1>();
    auto pb = psd.unchecked<1>();
    if (fb.shape(0) != pb.shape(0)) {
        throw std::invalid_argument("Frequency and PSD arrays must have equal length");
    }
    std::vector<std::size_t> idx;
    for (py::ssize_t i = 0; i < fb.shape(0); ++i) {
        if (fb(i) >= lo && fb(i) <= hi) {
            idx.push_back(static_cast<std::size_t>(i));
        }
    }
    if (idx.size() < 2) {
        return 0.0;
    }
    double total = 0.0;
    for (std::size_t k = 1; k < idx.size(); ++k) {
        const std::size_t a = idx[k - 1], b = idx[k];
        total += 0.5 * (pb(b) + pb(a)) * (fb(b) - fb(a));
    }
    return total;
}

py::array_t<double> correlation_matrix(py::array_t<double, py::array::c_style | py::array::forcecast> x) {
    auto buf = x.unchecked<2>();
    const py::ssize_t rows = buf.shape(0), cols = buf.shape(1);
    py::array_t<double> out({rows, rows});
    auto r = out.mutable_unchecked<2>();
    if (cols == 0) {
        for (py::ssize_t i = 0; i < rows; ++i)
            for (py::ssize_t j = 0; j < rows; ++j)
                r(i, j) = (i == j) ? 1.0 : 0.0;
        return out;
    }
    std::vector<double> z(static_cast<std::size_t>(rows) * static_cast<std::size_t>(cols));
    std::vector<double> norms(static_cast<std::size_t>(rows), 0.0);
    for (py::ssize_t i = 0; i < rows; ++i) {
        double mean = 0.0;
        for (py::ssize_t j = 0; j < cols; ++j) mean += buf(i, j);
        mean /= static_cast<double>(cols);
        double norm2 = 0.0;
        for (py::ssize_t j = 0; j < cols; ++j) {
            const double v = buf(i, j) - mean;
            z[static_cast<std::size_t>(i) * static_cast<std::size_t>(cols) + static_cast<std::size_t>(j)] = v;
            norm2 += v * v;
        }
        norms[static_cast<std::size_t>(i)] = std::sqrt(norm2);
    }
    for (py::ssize_t i = 0; i < rows; ++i) {
        const double ni = norms[static_cast<std::size_t>(i)];
        const double di = (ni > 0.0) ? ni : 1.0;
        for (py::ssize_t j = i; j < rows; ++j) {
            const double nj = norms[static_cast<std::size_t>(j)];
            const double dj = (nj > 0.0) ? nj : 1.0;
            double acc = 0.0;
            for (py::ssize_t c = 0; c < cols; ++c) {
                acc += z[static_cast<std::size_t>(i) * static_cast<std::size_t>(cols) + static_cast<std::size_t>(c)]
                     * z[static_cast<std::size_t>(j) * static_cast<std::size_t>(cols) + static_cast<std::size_t>(c)];
            }
            const double v = std::max(-1.0, std::min(1.0, acc / (di * dj)));
            r(i, j) = v;
            r(j, i) = v;
        }
    }
    return out;
}

// Chebyshev template matches for window length w, excluding self-matches.
// Early exit on the first coordinate makes this O(n^2) with a small constant.
long long chebyshev_matches(const double* x, py::ssize_t n, int w, double r) {
    const py::ssize_t nv = n - w + 1;
    if (nv <= 1) return 0;
    long long total = 0;
    for (py::ssize_t i = 0; i < nv; ++i) {
        for (py::ssize_t j = 0; j < nv; ++j) {
            if (i == j) continue;
            if (std::abs(x[i] - x[j]) > r) continue;
            bool match = true;
            for (int k = 1; k < w; ++k) {
                if (std::abs(x[i + k] - x[j + k]) > r) {
                    match = false;
                    break;
                }
            }
            if (match) ++total;
        }
    }
    return total;
}

double sample_entropy(py::array_t<double, py::array::c_style | py::array::forcecast> x,
                      int m, double r) {
    auto buf = x.unchecked<1>();
    const py::ssize_t n = buf.shape(0);
    if (m < 1 || r <= 0.0 || n < m + 2) return -1.0;
    const double* ptr = (n > 0) ? &buf(0) : nullptr;
    const long long b = chebyshev_matches(ptr, n, m, r);
    const long long a = chebyshev_matches(ptr, n, m + 1, r);
    if (b == 0 || a == 0) return -1.0;
    // Standard Richman & Moorman (2000): B = b/((N-m)*(N-m-1)), A = a/((N-m-1)*(N-m-2))
    const double n_m = static_cast<double>(n - m);
    const double n_m1 = static_cast<double>(n - m - 1);
    const double B = static_cast<double>(b) / (n_m * (n_m - 1.0));
    const double A = static_cast<double>(a) / (n_m1 * (n_m1 - 1.0));
    return -std::log(A / B);
}

double permutation_entropy(py::array_t<double, py::array::c_style | py::array::forcecast> x,
                           int order) {
    auto buf = x.unchecked<1>();
    const py::ssize_t n = buf.shape(0);
    if (order < 2 || order > 7 || n < order + 2) return -1.0;
    const py::ssize_t nv = n - order + 1;
    const double* ptr = (n > 0) ? &buf(0) : nullptr;
    std::vector<std::size_t> ranks(static_cast<std::size_t>(order));
    std::vector<std::size_t> codes;
    codes.reserve(static_cast<std::size_t>(nv));
    for (py::ssize_t i = 0; i < nv; ++i) {
        // Stable sort by (value, original index) reproduces numpy argsort(kind="stable").
        std::iota(ranks.begin(), ranks.end(), 0);
        std::stable_sort(ranks.begin(), ranks.end(), [&](std::size_t a, std::size_t b) {
            const double va = ptr[i + a], vb = ptr[i + b];
            if (va != vb) return va < vb;
            return a < b;
        });
        std::size_t code = 0;
        for (int k = 0; k < order; ++k) code = code * static_cast<std::size_t>(order) + ranks[static_cast<std::size_t>(k)];
        codes.push_back(code);
    }
    std::sort(codes.begin(), codes.end());
    double h = 0.0;
    const double inv_nv = 1.0 / static_cast<double>(nv);
    for (std::size_t i = 0; i < codes.size();) {
        std::size_t j = i + 1;
        while (j < codes.size() && codes[j] == codes[i]) ++j;
        const double p = static_cast<double>(j - i) * inv_nv;
        h -= p * std::log(p);
        i = j;
    }
    double log_fact = 0.0;
    for (int k = 2; k <= order; ++k) log_fact += std::log(static_cast<double>(k));
    const double v = h / log_fact;
    return std::max(0.0, std::min(1.0, v));
}

}  // namespace

PYBIND11_MODULE(ultron_native, m) {
    m.doc() = "Ultron C++ kernels for EEG signal analysis";
    m.def("rolling_rms", &rolling_rms, "Rolling root-mean-square (cumulative sum)");
    m.def("column_means", &column_means, "Mean across rows for each column");
    m.def("band_power_trapezoid", &band_power_trapezoid, "Trapezoidal band power integration");
    m.def("correlation_matrix", &correlation_matrix, "Row-wise Pearson correlation matrix");
    m.def("sample_entropy", &sample_entropy, "Sample entropy (Richman & Moorman)");
    m.def("permutation_entropy", &permutation_entropy, "Normalized Bandt-Pompe permutation entropy");
}
