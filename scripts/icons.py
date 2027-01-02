"""Small line symbols: one per kind of research, one per calculator. Colours come from CSS."""

KIND = {
    # a ring of observations with one filled: something was measured
    'study': '<circle cx="12" cy="12" r="8.5"/><circle class="f" cx="12" cy="12" r="3.6"/>',
    # a balance of two outcomes: something was simulated
    'experiment': '<path d="M12 3.2 20.8 12 12 20.8 3.2 12z"/><path d="M12 3.2v17.6"/>',
    # lines of argument
    'paper': '<path d="M4 5.5h16M4 10h16M4 14.5h16M4 19h9"/>',
    # checked and sealed
    'report': '<rect x="3.8" y="3.8" width="16.4" height="16.4" rx="1.5"/><path d="m8 12.3 2.9 2.9 5.3-6"/>',
    # one idea opened up
    'explainer': '<path d="M12 20.5V4.5M12 4.5C9.6 3.2 6.6 3 3.5 3.8v15.4c3.1-.8 6.1-.6 8.5 1.3 2.4-1.9 5.4-2.1 8.5-1.3V3.8C17.4 3 14.4 3.2 12 4.500z"/>',
}

TOOL = {
    'probabilistic-sharpe-ratio': '<path class="f" d="M24 33V15c3 6 4 15 13 17v1z"/><path d="M3 33h34"/><path d="M3 32C13 32 13 8 19 8s6 24 18 24"/><path class="a" d="M24 5v28"/>',
    'deflated-sharpe-ratio': '<path d="M3 33h34M4 33c3-12 7-12 10 0M10 33c3-15 7-15 10 0M17 33c3-10 7-10 10 0"/><path class="a" d="M25 33c2.5-36 8.5-36 11 0"/>',
    'sharpe-ratio-confidence': '<path d="M4 9v6M36 9v6M4 12h32M9 19v6M31 19v6M9 22h22"/><path class="a" d="M14.5 29v6M25.5 29v6M14.5 32h11M20 5v2"/>',
    'portfolio-risk': '<circle cx="15" cy="20" r="11"/><circle cx="25" cy="20" r="11"/><path class="a" d="M20 10.200a11 11 0 0 1 0 19.6 11 11 0 0 1 0-19.600z"/>',
    'position-size': '<path d="M4 9h32M4 32h32" stroke-dasharray="3 3"/><path d="M4 22h32"/><path class="a" d="M20 22v10M16.5 28.5 20 32l3.5-3.5"/>',
    'drawdown-recovery': '<path d="M3 10h34" stroke-dasharray="3 3"/><path class="f" d="M9 10c5 2 6 22 12 22s7-18 12-22z"/><path d="M3 14c3-1 4-4 6-4"/><path class="a" d="M9 10c5 2 6 22 12 22s7-18 12-22"/><path d="M33 10c2-1 3-3 4-5"/>',
    'monte-carlo-trading-simulator': '<path d="M4 34h33M4 22c6-1 9 3 14 1s10-9 19-8M4 22c7 0 10 7 17 7s10 1 16-1"/><path class="f" d="M4 22C14 20 24 12 37 6v22c-12 2-23-3-33-6z"/><path class="a" d="M4 22c6-3 9 1 15-4s11-4 18-8"/>',
    'risk-of-ruin': '<path d="M4 31h33" stroke-dasharray="3 3"/><path d="M4 10l6 4 5-5 5 9 5-3 4 8 3-2"/><path class="a" d="M32 21l3 10M31.500 27.500 35 31l2-4.500"/>',
    'kelly-criterion': '<path d="M4 34V5M4 34h33"/><path class="f" d="M4 34C10 8 18 8 22 12s9 14 13 22z"/><path d="M4 34C10 8 18 8 22 12s9 14 13 22"/><path class="a" d="M16.500 9.500V34"/>',
    'trading-expectancy': '<path d="M4 20h33"/><path d="M8 20v11M14 20v7M26 20v9"/><path class="a" d="M11 20V9M20 20V5M30 20v-8M34 20V8"/>',
    'portfolio-backtest-simulator': '<path d="M5 5v30h32"/><path d="M5 29c6-1 9-8 15-7s9-5 16-6"/><path class="a" d="M5 29c5-3 8-12 14-13s8-7 17-10"/>',
    'backtest-overfitting': '<path d="M4 20h10v14H4zM15 20h10v14H15zM26 20h10v14H26z"/><path class="f" d="M4 5h10v14H4zM26 5h10v14H26z"/><path class="a" d="M4 5h10v14H4zM26 5h10v14H26z"/><path d="M15 5h10v14H15z"/>',
    'strategy-robustness-analyzer': '<path d="M20 4 35 9v10c0 8-6 13-15 17C11 32 5 27 5 19V9z"/><path class="a" d="m13 19 5 5 10-11"/>',
    'correlation-matrix': '<path d="M5 5h30v30H5zM15 5v30M25 5v30M5 15h30M5 25h30"/><path class="f" d="M5 5h10v10H5zM15 15h10v10H15zM25 25h10v10H25z"/><path class="a" d="M5 5l30 30"/>',
    'sortino-ratio': '<path d="M3 18h34" stroke-dasharray="3 3"/><path d="M4 18c4-10 7-12 10-6l3 6M26 18c3-9 6-9 10-4"/><path class="f" d="M17 18c3 14 7 18 9 0z"/><path class="a" d="M17 18c3 16 7 20 9 0"/>',
    'rolling-returns': '<path d="M4 31h33M4 24c5-8 8-2 12-8s8 4 12-3 5-6 9-8"/><path class="a" d="M10 7h14v25H10zM27 12h6m-3-3 3 3-3 3"/>',
    'cagr': '<path d="M5 5v30h32"/><path d="M5 33c14-2 24-9 31-26"/><path class="a" d="M5 33 36 7M29 7h7v7"/>',
    'transaction-cost': '<path d="M4 34h33M5 6h6v28M14 12h5v22M22 17h5v17"/><path class="a" d="M30.5 23h6v11h-6z"/>',
}


def kind(k):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{KIND[k]}</svg>'


def tool(url):
    slug = url.rsplit('/', 1)[-1].replace('.html', '').replace('-calculator', '')
    return f'<svg viewBox="0 0 40 40" aria-hidden="true" stroke-linejoin="round">{TOOL[slug]}</svg>'
