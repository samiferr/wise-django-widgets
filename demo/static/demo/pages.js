document.addEventListener('alpine:init', () => {
    Alpine.data('wsPagesDemo', () => ({
        submittedValue: '',
        requiredError: false,

        async loadSampleSuggestions(pageUrl, signal) {
            const url = new URL(pageUrl);
            const response = await fetch(url.pathname, { signal });
            if (!response.ok) throw new Error('Could not read sample data');
            const { results } = await response.json();

            const search = url.searchParams.get('search') || '';
            const terms = search.toLowerCase().split(/[\s,]+/).filter(Boolean);
            const regions = url.searchParams.getAll('region');
            const codeFilter = (url.searchParams.get('code') || '').trim().toLowerCase();
            const matches = results.filter(({ label, code, region }) => {
                const values = [label.toLowerCase(), code.toLowerCase(), region.toLowerCase()];
                return (!regions.length || regions.includes(region)) && values[1].includes(codeFilter)
                    && terms.every(term => values.some(value => value.includes(term)));
            });
            const ordering = url.searchParams.get('ordering') || '';
            const key = ordering.replace(/^-/, '');
            const direction = ordering.startsWith('-') ? -1 : 1;
            if (key === 'id') matches.sort((left, right) => direction * (left.id - right.id));
            if (['name', 'code', 'region'].includes(key)) {
                matches.sort((left, right) => direction * left[key].localeCompare(right[key], 'en') || left.id - right.id);
            }
            const page = Number(url.searchParams.get('page')) || 1;
            const pageSize = Number(url.searchParams.get('page_size')) || 20;
            const end = page * pageSize;
            url.searchParams.set('page', page + 1);
            return {
                count: matches.length,
                results: matches.slice(end - pageSize, end),
                next: end < matches.length ? url.href : null,
            };
        },

        showSubmittedValue(event) {
            this.submittedValue = new FormData(event.target).get('country').trim();
            this.requiredError = !this.submittedValue;
        },
    }));
});
