document.addEventListener('alpine:init', () => {
    Alpine.data('wsAutocompleteSelect', (loadSuggestions) => window.wsAutocompleteBase(loadSuggestions, {
        initialId: '',
        initialLabel: '',
        labelController: null,

        init() {
            const input = this.$el.querySelector('[x-ref="input"]');
            const hidden = this.$el.querySelector('[x-ref="value"]');
            this.initialId = hidden.value;
            this.initialLabel = input.value;
            this.restoreSelection(input, hidden);
        },

        destroy() {
            this.cancelPending();
            this.labelController?.abort();
        },

        updateValidity(input, hidden) {
            const missing = input.getAttribute('aria-required') === 'true' && !hidden.value;
            input.setCustomValidity(missing ? 'Select an option from the list.' : '');
        },

        commitValue(item) {
            this.labelController?.abort();
            const hidden = this.$refs.value;
            const previousId = hidden.value;
            hidden.value = item?.id ?? '';
            this.setDisplayValue(item?.label ?? '');
            this.updateValidity(this.$refs.input, hidden);
            if (hidden.value !== previousId) hidden.dispatchEvent(new Event('change', { bubbles: true }));
        },

        onClose() {
            this.setDisplayValue(this.selected?.label ?? '');
        },

        restoreValue() {
            this.closeDropdown();
            this.restoreSelection(this.$refs.input, this.$refs.value);
        },

        restoreSelection(input, hidden) {
            this.labelController?.abort();
            hidden.value = this.initialId;
            this.selected = this.initialId ? { id: this.initialId, label: this.initialLabel } : null;
            this.query = this.initialLabel;
            input.value = this.initialLabel;
            this.updateValidity(input, hidden);
            if (this.initialId && !this.initialLabel) this.resolveInitialLabel(this.initialId);
        },

        async resolveInitialLabel(id) {
            const controller = new AbortController();
            this.labelController = controller;
            try {
                const url = new URL(this.$root.dataset.apiUrl, document.baseURI);
                url.pathname = `${url.pathname.replace(/\/?$/, '/')}${encodeURIComponent(id)}/`;
                const response = await fetch(url, {
                    headers: { Accept: 'application/json' },
                    signal: controller.signal,
                });
                if (!response.ok) return;
                const { label } = await response.json();
                if (controller.signal.aborted || typeof label !== 'string') return;
                this.initialLabel = label;
                this.selected = { id, label };
                if (!this.isOpen) this.setDisplayValue(label);
            } catch {
                // Keep the rendered ID when the detail endpoint is unavailable.
            }
        },
    }));
});
