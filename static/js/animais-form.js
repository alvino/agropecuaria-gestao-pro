
/* ==========================================
   FORMULÁRIO DE CADASTRO E EDIÇÃO
   ========================================== */

.animal-form-card {
    border: 1px solid #e1e8e3;
    border-radius: 10px;
    overflow: hidden;
    scroll-margin-top: 85px;
}

.animal-form-card .card-header {
    background: #fff;
    border-bottom: 1px solid #e5ebe7;
    padding: 16px 20px;
    font-size: .95rem;
    font-weight: 600;
    color: #315440;
    display: flex;
    align-items: center;
    gap: 10px;
}

.animal-form-card .card-header i {
    color: #198754;
    font-size: 1.1rem;
}

.animal-form-card .card-body {
    padding: 20px;
}

/* CAMPOS */

.animal-form-campo .form-label {
    font-size: .85rem;
    font-weight: 600;
    color: #405448;
    margin-bottom: 7px;
}

.animal-form-campo .form-control,
.animal-form-campo .form-select {
    min-height: 42px;
    border-color: #dce4df;
    border-radius: 7px;
    font-size: .9rem;
}

.animal-form-campo .form-control:focus,
.animal-form-campo .form-select:focus {
    border-color: #78ad8f;
    box-shadow: 0 0 0 .18rem rgba(25, 135, 84, .12);
}

.animal-form-campo textarea {
    min-height: 110px;
    resize: vertical;
}

.animal-form-campo .form-control:disabled,
.animal-form-campo .form-select:disabled {
    background: #f1f4f2;
    color: #64746a;
}

.animal-form-campo .form-text {
    font-size: .75rem;
    color: #758078;
}

.animal-form-erro {
    font-size: .78rem;
    color: #b42318;
    margin-top: 5px;
}

.animal-campo-invalido .form-control,
.animal-campo-invalido .form-select {
    border-color: #dc3545;
}

/* ORIENTAÇÕES */

.animal-form-orientacao {
    background: #f3f7f4;
    border: 1px solid #e2eae4;
    color: #52695b;
    border-radius: 7px;
    padding: 12px 14px;
    font-size: .8rem;
    line-height: 1.5;
}

.animal-form-orientacao i {
    color: #198754;
    margin-right: 5px;
}

.animal-form-protegido {
    background: #f2f4f3;
    border: 1px solid #dfe5e1;
    padding: 11px;
    border-radius: 7px;
    color: #64746a;
    font-size: .85rem;
}

/* PRÉVIA DA CLASSIFICAÇÃO */

.animal-classificacao-previa {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    background: #edf6f0;
    border: 1px solid #dcebe0;
    border-radius: 8px;
    padding: 15px;
    gap: 15px;
}

.animal-classificacao-previa small {
    display: block;
    color: #61786a;
    font-size: .75rem;
    margin-bottom: 5px;
}

.animal-classificacao-previa strong {
    display: block;
    color: #215d3b;
    font-size: .95rem;
}

/* COLUNA LATERAL */

.animal-form-lateral {
    position: sticky;
    top: 85px;
}

.animal-form-menu {
    display: flex;
    flex-direction: column;
    gap: 4px;
}

.animal-form-menu a {
    display: block;
    padding: 9px 10px;
    text-decoration: none;
    color: #52675a;
    font-size: .85rem;
    border-radius: 6px;
}

.animal-form-menu a:hover {
    background: #e8f3ec;
    color: #198754;
}

/* AÇÕES */

.animal-form-acoes {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    gap: 10px;
    background: #fff;
    border: 1px solid #dfe8e2;
    border-radius: 8px;
    padding: 16px 20px;
    margin-bottom: 20px;
}

.animal-form-acoes .btn {
    min-height: 42px;
    padding: 10px 20px;
}

/* RESPONSIVIDADE */

@media (max-width: 1199px) {

    .animal-form-lateral {
        position: static;
    }

}

@media (max-width: 767px) {

    .animal-form-card .card-body {
        padding: 15px;
    }

    .animal-form-card .card-header {
        padding: 14px 15px;
    }

    .animal-classificacao-previa {
        grid-template-columns: 1fr;
    }

    .animal-form-acoes {
        padding: 12px;
    }

    .animal-form-acoes .btn {
        flex: 1;
    }

}
