document.addEventListener('alpine:init', () => {
    Alpine.data('wsAutocompleteInput', (loadSuggestions) => window.wsAutocompleteBase(loadSuggestions, {
        get emptyMessage() {
            return this.query ? 'No matches. Press Enter to keep your text.' : 'No suggestions found.';
        },

        onSearchEdit() {
            this.selected = null;
        },

        commitValue(item) {
            this.setDisplayValue(item?.label ?? '');
            this.$refs.input.dispatchEvent(new Event('change', { bubbles: true }));
        },
    }));
});
