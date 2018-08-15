$(function () {
    // Initialize all autocomplete widgets except the one in the template
    // form used when a new formset is added.

    var $ac = $('.geonames-autocomplete');
    var fieldset = '<select id="featureClass">';
    fieldset += '<option value="pop" selected>Populated Place, Admin</option>';
    fieldset += '<option value="water">Water Body</option>';
    fieldset += '<option value="area">Region, Continent, Park</option>';
    fieldset += '<option value="rock">Mountain, Island, Desert, etc.</option>';
    fieldset += '<option value="spot">Locale (Airport, School, Refugee Camp, etc.)</option>';
    fieldset += '</select>';
    console.log(fieldset);
    $ac.parent().append(fieldset);
    function getFeatureClass(){
        var val = $('#featureClass').val();
        if (val === 'pop')
            return 'A,P';
        else if (val === 'water')
            return 'H';
        else if (val === 'area')
            return 'L';
        else if (val === 'rock')
            return 'T';
        else if (val === 'spot')
            return 'S';
    }
    $ac.select2({
        ajax: {
            delay: 250, // wait 250 milliseconds before triggering the request
            data: function (params) {
                var fc = function() { return getFeatureClass();}();
                return {
                    term: params.term, // search term
                    feature_class: fc
                };
            },
        }
    });

});