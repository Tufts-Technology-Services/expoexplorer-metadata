$(function () {
    var submitted = false;
   $('form').on('submit', function(e){

       if (submitted){

           return false;
       }
       // in case submission takes a while...
       $('footer').append('<div id="footer_mask"><span>Please wait...</span></div>');
       submitted = true;

   });

});