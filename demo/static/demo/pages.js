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
            const statuses = url.searchParams.getAll('status');
            const codeFilter = (url.searchParams.get('code') || '').trim().toLowerCase();
            const matches = results.filter(row => {
                // Countries are searched by name, code and region; other rows by all their values.
                const searched = row.label ? [row.label, row.code, row.region] : Object.values(row);
                const values = searched.map(value => String(value).toLowerCase());
                return (!regions.length || regions.includes(row.region))
                    && (!statuses.length || statuses.includes(row.status))
                    && (!codeFilter || row.code.toLowerCase().includes(codeFilter))
                    && terms.every(term => values.some(value => value.includes(term)));
            });
            const ordering = url.searchParams.get('ordering') || '';
            const key = ordering.replace(/^-/, '');
            const direction = ordering.startsWith('-') ? -1 : 1;
            if (key === 'id') matches.sort((left, right) => direction * (left.id - right.id));
            if (key && key !== 'id') {
                matches.sort((left, right) => direction * String(left[key]).localeCompare(String(right[key]), 'en', { numeric: true })
                    || left.id - right.id);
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
